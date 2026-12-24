"""Neo4j projection of the versioned family health documents."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from src.knowledge_topics import topic_data
from src.neo4j_utils import Neo4jConnection

_DATASET = "medqa-family-health"
_PREDICATES = {
    "RECOMMENDS_HABIT",
    "ADVISES_AVOIDING",
    "MAY_DISTRIBUTE",
    "RECOMMENDS_WEEKLY_ACTIVITY",
    "ENCOURAGES_ACTIVITY",
    "RECOMMENDS_VARIETY",
    "EXPLAINS",
    "REQUIRES_SEPARATION",
    "RECOMMENDS_HANDLING",
    "STORED_UNDER",
    "REHEATED_UNDER",
    "THAWED_BY",
    "REQUIRES_COOKING_CONDITION",
    "INSUFFICIENT_TO_ASSESS",
    "VALID_UNDER",
}
OBJECT_TYPES = {"Lifestyle", "Exercise", "FoodGroup", "Nutrient", "LabelTerm", "FoodHandling", "StorageCondition", "RiskFactor", "HealthIndicator", "Population"}


def _digest(value: object) -> str:
    body = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


def graph_snapshot() -> tuple[str, list[dict[str, Any]]]:
    """Validate the evidence package before making any database writes."""
    topics = [t for t in topic_data()["topics"] if t.get("domain") == "family_health"]
    version = _digest(topics)
    rows = []
    seen: set[str] = set()
    topic_ids: set[str] = set()
    for topic in topics:
        if topic["id"] in topic_ids or not topic["source"]["url"].startswith(
            "https://"
        ):
            raise ValueError("Invalid topic or source: " + topic["id"])
        topic_ids.add(topic["id"])
        source = dict(topic["source"])
        for fact in topic["facts"]:
            raw = fact["passage"]
            quote = fact["quote"]
            relation = fact["relation"]
            if (
                fact["id"] in seen
                or not quote.strip()
                or raw.count(quote) != 1
                or relation["predicate"] not in _PREDICATES
                or not fact["locator"]
                or relation["object_type"] not in OBJECT_TYPES
            ):
                raise ValueError("Invalid or ambiguous evidence: " + fact["id"])
            seen.add(fact["id"])
            subject_id = "topic:" + topic["id"]
            start = raw.index(quote)
            document_id = _digest(source)
            passage_id = _digest([document_id, fact["section"], raw])
            rows.append(
                {
                    "fact_id": fact["id"],
                    "key": _digest([version, fact["id"]]),
                    "topic_id": topic["id"],
                    "subject_id": subject_id,
                    "subject": topic["title"],
                    "aliases": topic["aliases"],
                    "object_id": _digest([relation["object_type"], relation["object"]]),
                    "object": relation["object"],
                    "object_type": relation["object_type"],
                    "predicate": relation["predicate"],
                    "condition": relation["condition"],
                    "population": relation["population"],
                    "scope": topic["scope"],
                    "locator": fact["locator"],
                    "quote": quote,
                    "start": start,
                    "end": start + len(quote),
                    "passage_id": passage_id,
                    "passage": raw,
                    "document_id": document_id,
                    "section": fact["section"],
                    "source": source,
                    "fingerprint": hashlib.sha256(quote.encode()).hexdigest(),
                    "review_status": topic.get("review_status", topic_data()["review_status"]),
                }
            )
    return version, rows


_CONSTRAINTS = {
    "MedqaFamilyDataset": "dataset",
    "MedqaFamilyRelease": "version",
    "MedqaFamilyEntity": "id",
    "MedqaFamilyFact": "key",
    "MedqaFamilyQuote": "id",
    "MedqaFamilyPassage": "id",
    "MedqaFamilySource": "id",
}

_IMPORT = """
MERGE (dataset:MedqaFamilyDataset {dataset: $dataset})
MERGE (release:MedqaFamilyRelease {version: $version})
MERGE (dataset)-[:HAS_RELEASE]->(release)
SET dataset.active_version = release.version
WITH dataset, release
UNWIND $rows AS row
MERGE (subject:MedqaFamilyEntity:HealthTopic {id: row.subject_id})
ON CREATE SET subject.name = row.subject
SET subject.entity_type = 'HealthTopic', subject.aliases = row.aliases
MERGE (object:MedqaFamilyEntity {id: row.object_id})
ON CREATE SET object.name = row.object, object.entity_type = row.object_type
FOREACH (_ IN CASE WHEN row.object_type = 'Lifestyle' THEN [1] ELSE [] END | SET object:Lifestyle)
FOREACH (_ IN CASE WHEN row.object_type = 'Exercise' THEN [1] ELSE [] END | SET object:Exercise)
FOREACH (_ IN CASE WHEN row.object_type = 'FoodGroup' THEN [1] ELSE [] END | SET object:FoodGroup)
FOREACH (_ IN CASE WHEN row.object_type = 'Nutrient' THEN [1] ELSE [] END | SET object:Nutrient)
FOREACH (_ IN CASE WHEN row.object_type = 'LabelTerm' THEN [1] ELSE [] END | SET object:LabelTerm)
FOREACH (_ IN CASE WHEN row.object_type = 'FoodHandling' THEN [1] ELSE [] END | SET object:FoodHandling)
FOREACH (_ IN CASE WHEN row.object_type = 'StorageCondition' THEN [1] ELSE [] END | SET object:StorageCondition)
FOREACH (_ IN CASE WHEN row.object_type = 'RiskFactor' THEN [1] ELSE [] END | SET object:RiskFactor)
FOREACH (_ IN CASE WHEN row.object_type = 'HealthIndicator' THEN [1] ELSE [] END | SET object:HealthIndicator)
FOREACH (_ IN CASE WHEN row.object_type = 'Population' THEN [1] ELSE [] END | SET object:Population)
MERGE (fact:MedqaFamilyFact:Fact {key: row.key})
ON CREATE SET fact += {id: row.fact_id, topic_id: row.topic_id, terms: row.aliases,
    predicate: row.predicate, condition: row.condition, population: row.population,
    scope: row.scope, review_status: row.review_status}
MERGE (release)-[:CONTAINS_FACT]->(fact)
MERGE (subject)-[:SUBJECT_OF]->(fact)
MERGE (fact)-[:HAS_OBJECT]->(object)
MERGE (q:MedqaFamilyQuote:Quote {id: row.key})
ON CREATE SET q += {text: row.quote, start: row.start, end: row.end,
    locator: row.locator, fingerprint: row.fingerprint}
MERGE (fact)-[:SUPPORTED_BY]->(q)
MERGE (p:MedqaFamilyPassage:Passage {id: row.passage_id})
ON CREATE SET p += {text: row.passage, section: row.section}
MERGE (q)-[:IN_PASSAGE]->(p)
MERGE (s:MedqaFamilySource:SourceDocument {id: row.document_id})
ON CREATE SET s += row.source
MERGE (p)-[:IN_DOCUMENT]->(s)
WITH DISTINCT dataset, release
SET dataset.active_version = release.version
"""


def import_family_graph(conn: Neo4jConnection) -> str:
    """Publish an immutable release and atomically switch the active pointer."""
    version, rows = graph_snapshot()
    for label, field in _CONSTRAINTS.items():
        conn.execute(
            f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{field} IS UNIQUE"
        )
    conn.execute(_IMPORT, {"dataset": _DATASET, "version": version, "rows": rows})
    return version


def activate_family_release(conn: Neo4jConnection, version: str) -> bool:
    """Restore a stored release, including its original facts and sources."""
    rows = conn.execute(
        """
        MATCH (d:MedqaFamilyDataset {dataset: $dataset})-[:HAS_RELEASE]->
              (r:MedqaFamilyRelease {version: $version})
        SET d.active_version = r.version
        RETURN r.version AS active
        """,
        {"dataset": _DATASET, "version": version},
    )
    return bool(rows)


_LOOKUP = """
MATCH (d:MedqaFamilyDataset {dataset: $dataset})-[:HAS_RELEASE]->(r:MedqaFamilyRelease)
WHERE r.version = d.active_version AND r.version = $version
MATCH (r)-[:CONTAINS_FACT]->(f:MedqaFamilyFact)<-[:SUBJECT_OF]-(subject:MedqaFamilyEntity)
MATCH (f)-[:HAS_OBJECT]->(object:MedqaFamilyEntity)
MATCH (f)-[:SUPPORTED_BY]->(q:MedqaFamilyQuote)-[:IN_PASSAGE]->(p:MedqaFamilyPassage)
      -[:IN_DOCUMENT]->(s:MedqaFamilySource)
WHERE f.id IN $fact_ids
RETURN f.id AS id, subject.name AS subject, f.predicate AS predicate, object.name AS object,
       properties(f) AS fact, properties(q) AS quote, p.text AS passage, p.section AS section,
       properties(s) AS source
ORDER BY f.id
LIMIT $limit
"""


def retrieve_family_edges(
    conn: Neo4jConnection, chunks: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Follow the source chain for selected passages and reject mismatched versions."""
    by_id = {c["chunk_id"].removeprefix("topic-"): c for c in chunks}
    if not by_id:
        return []
    version, expected = graph_snapshot()
    expected_by_id = {row["fact_id"]: row for row in expected}
    rows = conn.execute(
        _LOOKUP,
        {
            "dataset": _DATASET,
            "version": version,
            "fact_ids": list(by_id),
            "limit": len(by_id),
        },
    )
    edges = {}
    for row in rows:
        key = row["id"]
        chunk = by_id[key]
        canonical = expected_by_id[key]
        quote, fact, source = row["quote"], row["fact"], row["source"]
        if (
            quote.get("text") != chunk["content"]
            or quote.get("fingerprint") != chunk["content_sha256"]
            or row["passage"] != canonical["passage"]
            or row["section"] != canonical["section"]
            or any(quote.get(k) != canonical[k] for k in ("start", "end", "locator"))
            or any(source.get(k) != value for k, value in canonical["source"].items())
            or any(
                fact.get(k) != canonical[k]
                for k in (
                    "predicate",
                    "condition",
                    "population",
                    "scope",
                    "review_status",
                )
            )
            or any(row[k] != canonical[k] for k in ("subject", "object"))
        ):
            continue
        edges[key] = {
            "source": row["subject"],
            "relation_type": row["predicate"],
            "target": row["object"],
            "properties": {
                **source,
                "fact_id": key,
                "condition": fact["condition"],
                "population": fact["population"],
                "scope": fact["scope"],
                "quote": quote["text"],
                "quote_sha256": quote["fingerprint"],
                "source_file": chunk["file_path"],
                "section": row["section"],
                "locator": quote["locator"],
                "passage_id": canonical["passage_id"],
                "quote_start": quote["start"],
                "quote_end": quote["end"],
                "release": version,
                "review_status": fact["review_status"],
            },
        }
    return [edges[key] for key in by_id if key in edges]
