"""Verify all current clinical graph links and real prompt delivery without paid inference."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from src.agent import MedQAAgent
from src.graph_sources import bind_clinical_sources
from src.neo4j_graph import Neo4jGraphRetriever
from src.neo4j_utils import Neo4jConnection
from src.relation_rebuild import parse_curated_relations


async def main() -> None:
    root = Path.cwd()
    conn = Neo4jConnection()
    retriever = Neo4jGraphRetriever(conn)
    relations = parse_curated_relations(
        root / "data/raw", root / "data/entities/entities.json"
    )["relations"]
    rows = []
    for relation in relations:
        result = retriever.get_neighbors(
            relation["subject"], relation_type=relation["rel_type"]
        )
        bound = bind_clinical_sources(result)
        matched = [
            c
            for c in bound["source_chunks"]
            if relation["source"] in c["citation_aliases"]
        ]
        assert matched, relation
        rows.append(
            {
                "subject": relation["subject"],
                "predicate": relation["rel_type"],
                "object": relation["object"],
                "source": relation["source"],
                "current_source": matched[0]["file_path"],
                "sha256": matched[0]["content_sha256"],
            }
        )
    source = "hypertension.md#并发症"
    captured: list[str] = []

    class EmptyDocumentEngine:
        async def query_with_context(
            self, question: str, *, mode: str, system_prompt: str
        ) -> dict:
            captured.append(system_prompt)
            return {
                "data": {},
                "llm_response": f"本地文档的并发症记录包含脑卒中。[来源: {source}]",
            }

    result = await MedQAAgent(engine=EmptyDocumentEngine(), retriever=retriever).run(
        "高血压和脑卒中有什么关系？"
    )
    linked = [c for c in result["answer_evidence"]["claims"] if c["evidence_links"]]
    assert linked
    assert not linked[0]["unresolved_citations"]
    assert "data/raw/diseases/hypertension.md#并发症" in captured[0]
    assert "- 脑卒中" in captured[0]
    Path("evaluation/v3-clinical-source-acceptance.json").write_text(
        json.dumps(
            {
                "scope": "Real Docker clinical queries, fixed generation boundary; not a medical evaluation",
                "relations": rows,
                "legacy_link_resolved": True,
                "exact_section_in_generation_input": True,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    conn.close()
    print("Clinical source chains", len(rows), "legacy citation and model input passed")


if __name__ == "__main__":
    asyncio.run(main())
