"""Small attributed source topics and versioned relationship records."""

from __future__ import annotations

import copy
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.retrieval_prompt import escape_prompt_text

PATH = Path(__file__).resolve().parents[1] / "data/topics/core-topics.json"


@lru_cache(maxsize=1)
def topic_data() -> dict[str, Any]:
    """Load the installed source snapshot until restart."""
    value: dict[str, Any] = json.loads(PATH.read_text(encoding="utf-8"))
    return value


def topic_chunks(question: str) -> list[dict[str, Any]]:
    """Retrieve only explicit topic aliases, preserving original source quotes."""
    data = topic_data()
    chunks: list[dict[str, Any]] = []
    for topic in data["topics"]:
        if not any(alias.lower() in question.lower() for alias in topic["aliases"]):
            continue
        for fact in topic["facts"]:
            chunks.append(
                {
                    "chunk_id": "topic-" + fact["id"],
                    "file_path": "topic/" + fact["id"] + ".md",
                    "content": fact["quote"],
                    "explanation": fact["explanation"],
                    "section": fact["section"],
                    **topic["source"],
                    "scope": topic["scope"],
                    "review_status": data["review_status"],
                    "usage_conditions": data["usage_conditions"],
                    "provenance_method": "attributed_official_excerpt",
                    "content_sha256": hashlib.sha256(
                        fact["quote"].encode()
                    ).hexdigest(),
                }
            )
    return chunks


def topic_prompt(question: str) -> tuple[str, list[dict[str, Any]]]:
    """Render separate attributed excerpts; a source presence is not verification."""
    chunks = topic_chunks(question)
    if not chunks:
        return "", []
    lines = [
        "已核对出处的专题短摘录（未完成医学专业复核）：",
        "仅回答资料覆盖内容，保留条件；资料冲突时说明出处差异，不按优先级决定医学真伪。引用使用精确 [来源: topic/条目ID.md]。",
    ]
    for chunk in chunks:
        lines.extend(
            [
                f"[来源: {chunk['file_path']}] {chunk['title']} / {chunk['section']}",
                chunk["content"],
                "项目中文解释（非官方译文）：" + chunk["explanation"],
                "适用限制：" + chunk["scope"],
            ]
        )
    return escape_prompt_text(chr(10).join(lines)), chunks


def topic_catalog_rows() -> list[dict[str, Any]]:
    """Expose two topic-source records in the normal source inventory."""
    data = topic_data()
    return [
        {
            "id": "topic/" + topic["id"],
            **copy.deepcopy(topic["source"]),
            "entity_type": "topic",
            "source_description": "Source: CDC; unchanged short excerpts with project explanations",
            "curated_updated_at": topic["source"]["accessed_at"],
            "usage_conditions": data["usage_conditions"],
            "applicability": topic["scope"],
            "review_status": data["review_status"],
            "content_sha256": hashlib.sha256(
                json.dumps(topic, ensure_ascii=False, sort_keys=True).encode()
            ).hexdigest(),
            "missing_fields": [],
        }
        for topic in data["topics"]
    ]


def topic_relations() -> list[dict[str, Any]]:
    """Each relationship retains exact quote, source version and conservative meaning."""
    result: list[dict[str, Any]] = []
    for topic in topic_data()["topics"]:
        for relation in topic["relations"]:
            fact = next(f for f in topic["facts"] if f["id"] == relation["fact_id"])
            result.append(
                {
                    **copy.deepcopy(relation),
                    "source": copy.deepcopy(topic["source"]),
                    "quote": fact["quote"],
                    "section": fact["section"],
                    "source_fingerprint": hashlib.sha256(
                        fact["quote"].encode()
                    ).hexdigest(),
                    "review_status": "source_checked_not_clinically_reviewed",
                }
            )
    return result


def source_change_impact(previous: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare saved quote fingerprints and flag dependent records for review."""
    old = {
        fact["id"]: fact["quote_sha256"]
        for source in previous.get("sources", [])
        for fact in source.get("facts", [])
    }
    impact = []
    for topic in topic_data()["topics"]:
        previous_source = next(
            (
                s.get("source")
                for s in previous.get("sources", [])
                if s.get("topic_id") == topic["id"]
            ),
            None,
        )
        version_changed = (
            previous_source is not None and previous_source != topic["source"]
        )
        changed = [
            fact["id"]
            for fact in topic["facts"]
            if version_changed
            or old.get(fact["id"]) != hashlib.sha256(fact["quote"].encode()).hexdigest()
        ]
        if changed:
            impact.append(
                {
                    "topic_id": topic["id"],
                    "source_metadata_changed": version_changed,
                    "changed_or_new_fact_ids": changed,
                    "affected_relations": [
                        copy.deepcopy(r)
                        for r in topic["relations"]
                        if r["fact_id"] in changed
                    ],
                    "required_checks": [
                        "tests.test_knowledge_topics",
                        "tests.test_topic_agent",
                        "v3-dev-" + topic["id"],
                    ],
                    "action": "Recheck source, Chinese explanation, relationship meaning and examples; do not auto-approve.",
                }
            )
    return impact


def topic_reading(question: str) -> dict[str, Any]:
    """Return curated reading, not a paraphrase of a generated/personal answer."""
    from src.medical_core.safety import SafetyChecker

    if SafetyChecker().check(question).level.value in {
        "blocked",
        "emergency",
        "restricted",
    }:
        return {"schema_version": "1.0", "topics": [], "relations": []}
    paths = {c["file_path"] for c in topic_chunks(question)}
    topics = []
    for topic in topic_data()["topics"]:
        if not any("topic/" + f["id"] + ".md" in paths for f in topic["facts"]):
            continue
        topics.append(
            {
                "id": topic["id"],
                "title": topic["title"],
                "scope": topic["scope"],
                "source": copy.deepcopy(topic["source"]),
                "facts": copy.deepcopy(topic["facts"]),
                "review_status": topic_data()["review_status"],
            }
        )
    return {
        "schema_version": "1.0",
        "topics": topics,
        "relations": [
            r for r in topic_relations() if "topic/" + r["fact_id"] + ".md" in paths
        ],
    }
