"""Read-only acceptance checks for the combined Docker graph."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from src.family_evidence_graph import graph_snapshot, retrieve_family_edges
from src.knowledge_topics import topic_chunks, topic_data
from src.neo4j_graph import Neo4jGraphRetriever
from src.neo4j_utils import Neo4jConnection


def verify_graph(conn: Neo4jConnection) -> dict[str, Any]:
    """Check source package, medical retrieval and every active family fact."""
    packages = conn.execute(
        "MATCH (p:MedqaKnowledgePackage {id: 'medqa-v3-combined'}) RETURN properties(p) AS package"
    )
    if len(packages) != 1:
        raise ValueError("Combined package marker is missing")
    package = packages[0]["package"]
    version, rows = graph_snapshot()
    if package["family_version"] != version:
        raise ValueError("Installed app and graph source versions differ")
    counts = {}
    for label in (
        "Entity",
        "Disease",
        "Drug",
        "Fact",
        "Quote",
        "Passage",
        "SourceDocument",
    ):
        counts[label] = conn.execute(f"MATCH (n:{label}) RETURN count(n) AS count")[0][
            "count"
        ]
    if (
        counts["Entity"] != package["medical_entities"]
        or counts["Disease"] != 9
        or counts["Drug"] != 5
    ):
        raise ValueError("The medical graph is incomplete")
    graph_relations = conn.execute(
        "MATCH ()-[r:RELATED_TO]->() RETURN count(r) AS count"
    )[0]["count"]
    if graph_relations != package["medical_relationships"]:
        raise ValueError("Medical graph relationships were lost")
    retriever = Neo4jGraphRetriever(conn)
    if not retriever.get_neighbors("阿司匹林")["edges"]:
        raise ValueError("Existing medical relationship query failed")
    if not retriever.search_entities("睡眠", entity_type="HealthTopic")["nodes"]:
        raise ValueError("New topic lookup failed")
    chunks = list({chunk["chunk_id"]: chunk
                   for topic in topic_data()["topics"]
                   if topic.get("domain") == "family_health"
                   for chunk in topic_chunks(
                       ("美国" if topic["id"] in {"nutrition-label-us", "food-dates-spoilage"} else "")
                       + topic["aliases"][0], rank_family=False)
                   }.values())
    facts = retrieve_family_edges(conn, chunks)
    if {e["properties"]["fact_id"] for e in facts} != {row["fact_id"] for row in rows}:
        raise ValueError("Some family facts cannot be traced to their exact sources")
    totals = {
        "nodes": conn.execute("MATCH (n) RETURN count(n) AS count")[0]["count"],
        "relationships": conn.execute("MATCH ()-[r]->() RETURN count(r) AS count")[0][
            "count"
        ],
    }
    return {
        "package": package,
        "counts": counts,
        "totals": totals,
        "family_fact_ids": [e["properties"]["fact_id"] for e in facts],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=17687)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    local = dotenv_values(
        Path(__file__).resolve().parents[1] / ".env.v3-knowledge.local"
    )
    password = os.getenv("MEDQA_V3_GRAPH_PASSWORD") or local.get(
        "MEDQA_V3_GRAPH_PASSWORD"
    )
    if not password:
        parser.error("Set MEDQA_V3_GRAPH_PASSWORD or create .env.v3-knowledge.local")
    with Neo4jConnection(
        uri=f"bolt://127.0.0.1:{args.port}",
        user="neo4j",
        password=password,
    ) as conn:
        result = verify_graph(conn)
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
