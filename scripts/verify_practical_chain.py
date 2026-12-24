"""Check current practical facts through actual graph, Agent input and final evidence.

Generation is controlled to isolate propagation; this does not rate model answers.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from src.agent import MedQAAgent
from src.knowledge_topics import PRACTICAL_PATH
from src.neo4j_graph import Neo4jGraphRetriever
from src.neo4j_utils import Neo4jConnection


async def verify(connection: Neo4jConnection) -> dict[str, Any]:
    package = json.loads(PRACTICAL_PATH.read_text(encoding="utf-8"))
    records = []
    for topic in package["topics"]:
        for fact in topic["facts"]:
            captured: list[str] = []

            async def generate(question: str, prompt: str, captured: list[str] = captured) -> str:
                captured.append(prompt)
                return "本运行用于核对检索输入。"

            agent = MedQAAgent(retriever=Neo4jGraphRetriever(connection), direct_generate=generate)
            question = topic["aliases"][0] + " " + " ".join(fact["terms"])
            result = await agent.run(question)
            path = "topic/" + fact["id"] + ".md"
            sources = result["answer_evidence"]["sources"]
            edges = [e for e in result["fused_context"]["evidence"] if e.get("kind") == "neo4j_triple"]
            properties = [e["payload"].get("properties", {}) for e in edges]
            checks = {
                "exact_quote_in_model_input": bool(captured) and fact["quote"] in captured[0],
                "path_in_model_input": bool(captured) and path in captured[0],
                "matching_version_graph_fact": any(p.get("fact_id") == fact["id"] and p.get("quote") == fact["quote"] for p in properties),
                "quote_in_final_evidence": any(s.get("source_file") == path and fact["quote"] in s.get("excerpt", "") for s in sources),
            }
            if result.get("neo4j_unavailable"):
                checks["graph_ready"] = False
            records.append({"id": fact["id"], "question": question, "checks": checks, "passed": all(checks.values()),
                            "observed_graph_facts": [p.get("fact_id") for p in properties],
                            "graph_unavailable": result.get("neo4j_unavailable"),
                            "generation_path": result.get("domain")})
    return {"scope": "Actual V3 Docker and Agent; generation replaced only for input/evidence propagation",
            "cases": records, "passed": sum(r["passed"] for r in records), "total": len(records),
            "medical_quality_assessed": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new report")
    root = Path(__file__).resolve().parents[1]
    password = dotenv_values(root / ".env.v3-knowledge.local").get("MEDQA_V3_GRAPH_PASSWORD")
    with Neo4jConnection(uri="bolt://127.0.0.1:17687", user="neo4j", password=password) as conn:
        report = asyncio.run(verify(conn))
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    print(report["passed"], "/", report["total"])
    if report["passed"] != report["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
