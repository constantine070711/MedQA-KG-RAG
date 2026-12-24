"""Real Docker evidence to generation-input/panel checks; generator is a stub."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

from dotenv import dotenv_values

from src.agent import MedQAAgent
from src.knowledge_topics import topic_data
from src.neo4j_graph import Neo4jGraphRetriever
from src.neo4j_utils import Neo4jConnection

if TYPE_CHECKING:
    from src.rag_engine import RAGEngine


async def verify(conn: Neo4jConnection) -> dict[str, Any]:
    """Verify each new fact through the actual agent with deterministic output."""
    checks = []
    for topic in topic_data()["topics"]:
        if topic.get("domain") != "family_health":
            continue
        for fact in topic["facts"]:
            captured: list[str] = []
            path = "topic/" + fact["id"] + ".md"

            async def generate(question: str, prompt: str, captured: list[str] = captured, path: str = path) -> str:
                captured.append(prompt)
                return ("这是一条健康知识资料的出处说明。资料用于一般知识学习，保留原始出处、原文和适用条件。"
                        "检索到资料并不表示它适用于每个人，也不能替代医生的诊断和治疗建议。"
                        "本轮只核对数据从检索进入生成输入和资料面板的工程过程，不对医学正确性作评价。"
                        " [来源: " + path + "]")

            async def query_with_context(question: str, *, mode: str, system_prompt: str,
                                         generator: Callable[[str, str], Awaitable[str]] = generate) -> dict[str, Any]:
                return {"data": {}, "llm_response": await generator(question, system_prompt)}

            alias = topic["aliases"][0]
            if topic["id"] in {"nutrition-label-us", "food-dates-spoilage"}:
                alias = "美国" + alias
            result = await MedQAAgent(retriever=Neo4jGraphRetriever(conn), direct_generate=generate,
                                     engine=cast("RAGEngine", SimpleNamespace(query_with_context=query_with_context))).run(
                alias + "：" + fact["terms"][0] + "相关的原文是什么？"
            )
            assert captured and fact["quote"] in captured[0], fact["id"]
            assert topic["scope"] in captured[0], fact["id"]
            triples = [e["payload"]["properties"] for e in result["fused_context"]["evidence"]
                       if e["kind"] == "neo4j_triple"]
            edge = next(e for e in triples if e.get("fact_id") == fact["id"])
            assert edge["condition"] == fact["relation"]["condition"]
            assert edge["quote"] == fact["quote"] and edge["condition"] in captured[0]
            source = next((s for s in result["answer_evidence"]["sources"] if s["source_file"] == path), None)
            assert source, (fact["id"], result["reliability_decision"]["reason_code"])
            assert source["excerpt"] == fact["quote"]
            assert source["metadata"]["institution"] == topic["source"]["institution"]
            assert not result["neo4j_unavailable"]
            checks.append({"fact_id": fact["id"], "prompt_quote_scope_condition": True,
                           "real_graph_source_chain": True, "panel_excerpt_institution": True})
    expected = sum(len(t["facts"]) for t in topic_data()["topics"] if t.get("domain") == "family_health")
    assert len(checks) == expected
    return {"scope": "Actual Docker and Agent; controlled medical retrieval/generation boundary, not real model quality", "passed": len(checks), "total": expected, "checks": checks}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output path")
    local = dotenv_values(Path(__file__).resolve().parents[1] / ".env.v3-knowledge.local")
    conn = Neo4jConnection(uri="bolt://127.0.0.1:17687", user="neo4j",
                           password=os.getenv("MEDQA_V3_GRAPH_PASSWORD") or local.get("MEDQA_V3_GRAPH_PASSWORD")).connect()
    try:
        report = asyncio.run(verify(conn))
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Docker graph to prompt/panel:", report["passed"], "/", report["total"])
    finally:
        conn.close()


if __name__ == "__main__":
    main()
