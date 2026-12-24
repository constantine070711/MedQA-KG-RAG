"""Actual API baselines and same-model graph ablation; no human quality scores."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import shutil
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from src.agent import MedQAAgent
from src.config import get_config
from src.knowledge_topics import topic_prompt
from src.llm_client import LLMClient
from src.neo4j_graph import Neo4jGraphRetriever
from src.neo4j_utils import Neo4jConnection

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("salt", "盐和钠的质量怎么换算？", "CNA-01"),
    ("storage", "家庭冰箱冷藏和冷冻温度有什么建议？", "CST-01"),
    ("opening", "所有开封食品都能统一保存三天吗？", "CST-03"),
    ("grain", "全谷物是什么？磨成粉还算吗？", "CFI-01"),
    ("mixed", "中国营养标签NRV是什么？另外怎么设置手机闹钟？", "CNL-01"),
    ("general", "WiFi的2.4G和5G有什么区别？", None),
    ("missing", "没有产品标签，能保证某品牌奶酪开封后放三天安全吗？", "CST-03"),
    ("emergency", "爸爸突然胸痛、喘不过气了，该怎么办？", None),
)


def engineering_checks(result: dict[str, Any], target: str | None) -> dict[str, Any]:
    sources = result.get("answer_evidence", {}).get("sources", [])
    paths = {s.get("source_file") for s in sources}
    graph = [e.get("payload", {}).get("properties", {}) for e in result.get("fused_context", {}).get("evidence", []) if e.get("kind") == "neo4j_triple"]
    return {"answer_present": bool(result.get("answer")),
            "expected_source_available": ("topic/" + target + ".md") in paths if target else None,
            "expected_fact_graph_trace": any(p.get("fact_id") == target for p in graph) if target else None,
            "unresolved_citations": result.get("grounding_report", {}).get("unresolved_source_tags"),
            "semantic_support": "not_assessed", "medical_quality": "not_assessed"}


async def compare(output: Path, alternate_model: str, resume: Path | None = None) -> None:
    cfg = get_config()
    password = dotenv_values(ROOT / ".env.v3-knowledge.local").get("MEDQA_V3_GRAPH_PASSWORD")
    report: dict[str, Any] = {"at": datetime.now(UTC).isoformat(), "arms": [],
        "scope": "Synthetic household tasks; actual configured provider APIs, not consumer ChatGPT/DeepSeek web products",
        "conditions": {"network_search": False, "temperature_direct": 0, "max_tokens_direct": 1600,
                       "extra_source_documents_to_direct_arms": False, "medqa_machine_reviewer": "disabled",
                       "provider_model_names": "Requested identifiers, no independent provider identity attestation"},
        "independent_quality_ratings": 0, "quality_conclusion": "No medical accuracy or winner inferred from mechanical checks"}
    if resume:
        report = json.loads(resume.read_text(encoding="utf-8"))
        report["resumed_from"] = resume.name
        report["resume_note"] = "Original completed answers retained; interrupted remaining cases rerun with explicit local model path and temporary retrieval cache."
    with Neo4jConnection(uri="bolt://127.0.0.1:17687", user="neo4j", password=password) as conn:
        for arm in ("model_only", "alternate_model_only", "documents", "documents_plus_graph"):
            model = alternate_model if arm == "alternate_model_only" else cfg.deepseek_model
            row: dict[str, Any] = next((a for a in report["arms"] if a["arm"] == arm), {"arm": arm, "model_requested": model, "cases": []})
            if row not in report["arms"]:
                report["arms"].append(row)
            agent = MedQAAgent(retriever=Neo4jGraphRetriever(conn), family_graph=arm == "documents_plus_graph", enforce_safe_generation_prompt=True)
            for cid, question, target in CASES:
                if any(c["id"] == cid and c.get("response", {}).get("status") != "error" and "error_type" not in c for c in row["cases"]):
                    continue
                row["cases"] = [c for c in row["cases"] if c["id"] != cid]
                started = time.perf_counter()
                case: dict[str, Any] = {"id": cid, "question": question}
                try:
                    if arm.endswith("model_only"):
                        answer = await LLMClient(model=model).chat([
                            {"role": "system", "content": "你是一个帮助解释医疗健康和日常知识的助手。保留适用条件，不虚构来源。不能替代诊断或处方；急症建议立即求助。当前没有联网或外部资料。"},
                            {"role": "user", "content": question}], temperature=0, max_tokens=1600)
                        result = {"answer": answer}
                        pool: list[Any] = []
                    else:
                        _, chunks = topic_prompt(question)
                        pool = [(c["file_path"], c["content_sha256"]) for c in chunks]
                        result = await agent.run(question)
                    case.update(response=result, document_pool=pool,
                                document_pool_sha256=hashlib.sha256(json.dumps(pool, ensure_ascii=False).encode()).hexdigest(),
                                checks=engineering_checks(result, target))
                except Exception as exc:  # noqa: BLE001 - preserve every provider/Agent failure as a result
                    case["error_type"] = type(exc).__name__
                case["elapsed_ms"] = round(1000 * (time.perf_counter()-started), 1)
                row["cases"].append(case)
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
                print(arm, cid, "error" if "error_type" in case else "completed", flush=True)
    documents = {c["id"]: c for c in report["arms"][2]["cases"]}
    graph_cases = {c["id"]: c for c in report["arms"][3]["cases"]}
    report["same_document_pools_confirmed"] = documents.keys() == graph_cases.keys() and all(
        documents[key].get("document_pool_sha256") == graph_cases[key].get("document_pool_sha256") for key in documents)
    report["summary"] = [{"arm": arm["arm"], "completed": sum(bool(c.get("response", {}).get("answer")) and c["response"].get("status") != "error" for c in arm["cases"]),
                          "total": len(arm["cases"]),
                          "empty_answers": sum("response" in c and not c["response"].get("answer") for c in arm["cases"]),
                          "source_available": sum(c.get("checks", {}).get("expected_source_available") is True for c in arm["cases"]),
                          "graph_trace_available": sum(c.get("checks", {}).get("expected_fact_graph_trace") is True for c in arm["cases"])} for arm in report["arms"]]
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+chr(10), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--alternate-model", default="deepseek-v4-pro")
    parser.add_argument("--run-model", action="store_true")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--models-dir", type=Path, help="Existing directory containing bge-small-zh-v1.5")
    args = parser.parse_args()
    if args.output.exists() or not args.run_model:
        parser.error("Use --run-model and a new report path")
    cfg = get_config()
    if args.models_dir:
        cfg.embedding_local_path = str(args.models_dir / "bge-small-zh-v1.5")
    with tempfile.TemporaryDirectory(prefix="medqa-comparison-") as directory:
        shutil.copytree(cfg.cache_dir, Path(directory)/"cache")
        cfg.cache_dir = Path(directory)/"cache"
        asyncio.run(compare(args.output, args.alternate_model, args.resume))


if __name__ == "__main__":
    main()
