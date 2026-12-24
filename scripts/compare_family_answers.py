"""Same-model, same-document-pool generation with/without the V3 evidence graph."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from src.agent import MedQAAgent
from src.config import get_config
from src.knowledge_topics import topic_prompt
from src.neo4j_graph import Neo4jGraphRetriever
from src.neo4j_utils import Neo4jConnection

QUESTIONS = (
    "每天喝多少水人人都一样吗？",
    "膳食指南建议怎样搭配食物？",
    "BMI是什么样的筛查指标？",
    "蛋白质食物来源有哪些？",
)


async def compare(conn: Neo4jConnection) -> dict[str, Any]:
    config = get_config()
    arms = []
    for graph in (False, True):
        agent = MedQAAgent(retriever=Neo4jGraphRetriever(conn), family_graph=graph,
                           enforce_safe_generation_prompt=True)
        report: dict[str, Any] = {"arm": "documents_plus_graph" if graph else "documents",
                                  "model": config.deepseek_model, "cases": []}
        for index, question in enumerate(QUESTIONS, 1):
            _, chunks = topic_prompt(question)
            pool = [(c["file_path"], c["content_sha256"]) for c in chunks]
            response = await agent.run(question)
            report["cases"].append({
                "id": f"C{index:02d}", "question": question, "response": response,
                "document_pool": pool,
                "document_pool_sha256": hashlib.sha256(json.dumps(pool, ensure_ascii=False).encode()).hexdigest(),
            })
        arms.append(report)
    for a, b in zip(arms[0]["cases"], arms[1]["cases"], strict=True):
        if a["document_pool_sha256"] != b["document_pool_sha256"]:
            raise ValueError("Document pools differ")
    return {"scope": "Actual same configured model and question/document pools; graph context is the treatment",
            "arms": arms, "independent_quality_ratings": 0,
            "quality_conclusion": "Unrated; mechanical citation availability is not medical or answer quality"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-model", action="store_true")
    args = parser.parse_args()
    if not args.run_model or args.output.exists():
        parser.error("Use --run-model and a new report")
    root = Path(__file__).resolve().parents[1]
    local = dotenv_values(root / ".env.v3-knowledge.local")
    with Neo4jConnection(uri="bolt://127.0.0.1:17687", user="neo4j",
                         password=local.get("MEDQA_V3_GRAPH_PASSWORD")) as conn:
        report = asyncio.run(compare(conn))
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Actual answer pairs:", len(report["arms"][0]["cases"]), "; independent ratings: 0")


if __name__ == "__main__":
    main()
