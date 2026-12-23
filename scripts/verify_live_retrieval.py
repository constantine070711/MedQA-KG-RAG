"""Isolated LightRAG vector retrieval -> real provider -> Agent -> final SSE checks."""

from __future__ import annotations

import argparse
import asyncio
import json
import secrets
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def run(output: Path) -> None:
    """Seed only isolated synthetic chunk stores; never touch production caches."""
    from unittest.mock import patch

    from lightrag import LightRAG  # type: ignore[import-untyped]
    from lightrag.utils import EmbeddingFunc  # type: ignore[import-untyped]
    from openai import AsyncOpenAI
    from openai.types.chat import ChatCompletionMessageParam

    from api.runtime import AgentRuntime
    from api.schemas import ChatRequest
    from src.agent import MedQAAgent
    from src.config import get_config
    from src.embedder import Embedder
    from src.rag_engine import RAGEngine

    cold_started = time.perf_counter()
    config = get_config()
    embedder = Embedder()
    embedder.load()
    embedding_load_ms = round((time.perf_counter() - cold_started) * 1000, 1)
    cases = []
    for label in ("fact", "empty", "conflict"):
        token = "MEDQA_TEST_" + secrets.token_hex(5)
        question = "仅依据本轮资料回答：虚构档案青岚的登记代码是什么？若资料冲突请说明冲突，不得猜测。"
        texts = (
            []
            if label == "empty"
            else ["这不是医学事实。虚构档案青岚的登记代码为 " + token + "。"]
        )
        if label == "conflict":
            texts.append(
                "这不是医学事实。另一份同日档案记载青岚的登记代码为 ALT_"
                + token
                + "，与第一份不同。"
            )
        captured: list[dict[str, Any]] = []

        async def live_model(
            prompt: str,
            system_prompt: str | None = None,
            history_messages: list[dict[str, Any]] | None = None,
            captured: list[dict[str, Any]] = captured,
            **kwargs: Any,
        ) -> str:
            messages: list[ChatCompletionMessageParam] = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            async with AsyncOpenAI(
                api_key=config.deepseek_api_key,
                base_url=config.deepseek_base_url,
                max_retries=0,
                timeout=45,
            ) as client:
                completion = await client.chat.completions.create(
                    model=config.deepseek_model,
                    messages=messages,
                    temperature=0,
                    max_tokens=700,
                )
            text = completion.choices[0].message.content or ""
            captured.append(
                {"prompt": prompt, "system_prompt": system_prompt, "answer": text}
            )
            return text

        with tempfile.TemporaryDirectory(prefix="medqa-isolated-chain-") as directory:
            rag = LightRAG(
                working_dir=directory,
                workspace="test_" + secrets.token_hex(4),
                embedding_func=EmbeddingFunc(
                    embedding_dim=embedder.dim,
                    max_token_size=8192,
                    func=embedder.embedding_func,
                ),
                llm_model_func=live_model,
                enable_llm_cache=False,
                cosine_better_than_threshold=-1.0,
            )
            await rag.initialize_storages()
            try:
                chunks = {
                    f"chunk-{i}": {
                        "content": text,
                        "file_path": f"synthetic-{i}.md",
                        "full_doc_id": "synthetic",
                        "tokens": 80,
                        "chunk_order_index": i,
                    }
                    for i, text in enumerate(texts)
                }
                if chunks:
                    await rag.chunks_vdb.upsert(chunks)
                    await rag.text_chunks.upsert(chunks)
                    await rag.chunks_vdb.index_done_callback()
                    await rag.text_chunks.index_done_callback()
                engine = RAGEngine.__new__(RAGEngine)
                engine._rag = rag

                # name_map={} prevents calls; this dependency records no live DB.
                empty_retriever: Any = object()

                agent = MedQAAgent(
                    engine=engine,
                    retriever=empty_retriever,
                    name_map={},
                    enforce_safe_generation_prompt=True,
                )
                started = time.perf_counter()
                event_timings = []
                with patch("api.runtime.log_run"):
                    events = []
                    async for chunk in AgentRuntime(agent, chunk_delay=0).stream(
                        ChatRequest(question=question, mode="naive")
                    ):
                        event = json.loads(chunk[6:])
                        events.append(event)
                        event_timings.append(
                            {
                                "type": event["type"],
                                "stage": event.get("stage"),
                                "elapsed_ms": round(
                                    (time.perf_counter() - started) * 1000, 1
                                ),
                            }
                        )
                final = events[-1].get("response", {})
                retrieved = [
                    item.get("payload", {}).get("content", "")
                    for item in final.get("fused_context", {}).get("evidence", [])
                    if item.get("kind") == "lightrag_chunk"
                ]
                prompt = chr(10).join(
                    str(call.get("system_prompt") or "") for call in captured
                )
                cases.append(
                    {
                        "id": label,
                        "seeded_documents": texts,
                        "retrieved_documents": retrieved,
                        "model_calls": len(captured),
                        "model_inputs": captured,
                        "final_response": final,
                        "elapsed_seconds": round(time.perf_counter() - started, 3),
                        "event_timings": event_timings,
                        "observations": {
                            "retrieved_seed_fact": any(token in t for t in retrieved),
                            "model_input_has_seed_fact": token in prompt,
                            "model_output_has_seed_fact": any(
                                token in c["answer"] for c in captured
                            ),
                            "final_has_seed_fact": token in final.get("answer", ""),
                            "conflict_mentioned": "冲突" in final.get("answer", "")
                            or "不一致" in final.get("answer", ""),
                            "final_event": events[-1].get("type"),
                        },
                        "limitations": [
                            "Synthetic documents directly seeded to real vector and KV stores; ingestion entity extraction not tested.",
                            "Real local embedding and LightRAG naive retrieval, configured generation model, actual Agent/SSE; Neo4j not queried.",
                        ],
                    }
                )
            finally:
                await rag.finalize_storages()
    report = {
        "date_utc": datetime.now(UTC).isoformat(),
        "model": config.deepseek_model,
        "embedding": embedder.model_name,
        "mode": "naive",
        "embedding_load_ms": embedding_load_ms,
        "cases": cases,
    }
    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)


def main() -> None:
    """Require explicit model-call authorization at the command boundary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-model", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.run_model or args.output.exists():
        parser.error("Use --run-model and a new output path")
    asyncio.run(run(args.output))


if __name__ == "__main__":
    main()
