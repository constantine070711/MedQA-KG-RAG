"""Small attributed source topics and versioned relationship records."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.knowledge_governance import apply_governance, governance_data
from src.retrieval_prompt import escape_prompt_text

PATH = Path(__file__).resolve().parents[1] / "data/topics/core-topics.json"
FAMILY_PATH = PATH.with_name("family-topics.json")
NUTRITION_PATH = PATH.with_name("nutrition-food-topics.json")
EXTENDED_PATH = PATH.with_name("family-extended-topics.json")
PRACTICAL_PATH = PATH.with_name("family-practical-topics.json")


@lru_cache(maxsize=1)
def topic_data() -> dict[str, Any]:
    """Load the installed source snapshot until restart."""
    value: dict[str, Any] = json.loads(PATH.read_text(encoding="utf-8"))
    for path in (FAMILY_PATH, NUTRITION_PATH, EXTENDED_PATH, PRACTICAL_PATH):
        value["topics"].extend(json.loads(path.read_text(encoding="utf-8"))["topics"])
    return apply_governance(value, governance_data())


def matches_term(text: str, term: str) -> bool:
    """Match Chinese phrases literally and Latin aliases at word boundaries."""
    if term.isascii():
        return bool(re.search(r"(?<![a-z0-9_])" + re.escape(term) + r"(?![a-z0-9_])", text, re.IGNORECASE))
    return re.sub(r"\s+", "", term).casefold() in re.sub(r"\s+", "", text).casefold()


def topic_selection(question: str) -> tuple[set[str], list[str]]:
    """Match explicit populations; a disease keyword is not coverage of all questions."""
    text = re.sub(r"\s+", "", question.lower())
    selected: set[str] = set()
    notes = []
    for note in topic_data().get("governance_notes", []):
        if any(matches_term(question, alias) for alias in note["aliases"]):
            notes.append(note["note"])
    if "高血压" in text or re.search(r"\bhypertension\b", question, re.IGNORECASE):
        if re.search(
            r"肺动脉高血压|肺高血压|颅内高血压|妊娠.{0,4}高血压|高血压.{0,4}妊娠|pulmonary|intracranial|pregnan",
            text,
        ):
            notes.append(
                "当前高血压基础专题未覆盖肺动脉、颅内或妊娠相关高血压，不能直接套用。"
            )
        else:
            selected.add("hypertension")
    if "糖尿病" in text or re.search(
        r"\b(?:diabetes|t[12]dm)\b", question, re.IGNORECASE
    ):
        excluded = re.search(
            r"(?<![a-z0-9])(?:1|一|i)型|糖尿病(?:1|一|i)型|妊娠.{0,4}糖尿病|糖尿病.{0,4}妊娠|gestational",
            text,
        ) or re.search(r"\b(?:type\s*(?:1|i)\b|t1dm\b)", question, re.IGNORECASE)
        explicit = re.search(
            r"(?<![a-z0-9])(?:2|二|ii)型糖尿病|糖尿病(?:2|二|ii)型", text
        ) or re.search(
            r"\b(?:type\s*(?:2|ii)\s+diabetes|t2dm)\b", question, re.IGNORECASE
        )
        if excluded:
            notes.append(
                "当前资料仅为2型糖尿病基础专题，未覆盖1型、妊娠糖尿病或不同类型的对比。"
            )
        elif explicit:
            selected.add("type2-diabetes")
        else:
            notes.append(
                "“糖尿病”有不同类型。当前官方专题仅覆盖2型，请明确类型后查看；不会自动当作2型。"
            )
    if selected:
        notes.append(
            "匹配到基础专题不表示已覆盖本题：目前仅有症状、基础评估与风险/机制短摘录；药物、诊断阈值和治疗方案未覆盖。"
        )
    for topic in topic_data()["topics"]:
        if topic.get("domain") != "family_health" or not any(
            matches_term(question, term) for term in topic["aliases"]
        ):
            continue
        if any(re.search(pattern, question, re.IGNORECASE) for pattern in topic.get("exclude", [])):
            notes.append(topic["scope"])
            continue
        selected.add(topic["id"])
    # Prefer domestic sources for the same concrete topic unless a comparison
    # or an explicit foreign jurisdiction is requested.
    cn_groups = {t.get("exclusive_group") for t in topic_data()["topics"]
                 if t["id"] in selected and t.get("region") == "CN" and t.get("exclusive_group")}
    if cn_groups and not re.search(r"美国|FDA|%DV|use.by|best.before|United States", question, re.IGNORECASE):
        foreign_groups = {"nutrition-label-us": "nutrition-label", "food-dates-spoilage": "food-dates"}
        selected.difference_update(tid for tid, group in foreign_groups.items() if group in cn_groups)
    elif re.search(r"美国|FDA|United States", question, re.IGNORECASE) and not re.search(r"中国|NRV|国标|比较|对比", question, re.IGNORECASE):
        selected.difference_update(t["id"] for t in topic_data()["topics"]
                                   if t.get("region") == "CN" and t.get("exclusive_group"))
    if not re.search(r"美国|FDA|use.by|best.before|比较|对比|United States", question, re.IGNORECASE):
        if "cn-food-storage" in selected:
            selected.discard("food-dates-spoilage")
            if re.search("温度|几度|多少度", question) and not re.search("容器|分装|比较|对比", question):
                selected.discard("leftovers-storage")
        if "cn-water-conditions" in selected:
            # Low physical activity here is a drinking-water condition, not an
            # independent request for a weekly exercise programme.
            other = question.replace("身体活动", "").replace("低活动", "")
            if not re.search("运动|锻炼|健身|每周|有氧|力量", other):
                selected.discard("adult-physical-activity")
    return selected, notes


def _facet_score(question: str, terms: list[str]) -> int:
    """Count matched characters once so nested aliases cannot inflate a facet."""
    remaining = question
    score = 0
    for term in sorted(set(terms), key=len, reverse=True):
        if matches_term(remaining, term):
            score += len(term)
            remaining = re.sub(re.escape(term), " ", remaining, flags=re.IGNORECASE)
    return score


def topic_chunks(question: str, *, rank_family: bool = True) -> list[dict[str, Any]]:
    """Retrieve only explicit topic aliases, preserving original source quotes."""
    data = topic_data()
    chunks: list[dict[str, Any]] = []
    selected, _ = topic_selection(question)
    for topic in data["topics"]:
        if topic["id"] not in selected:
            continue
        facts = topic["facts"]
        if rank_family and topic.get("domain") == "family_health":
            # Topic aliases admit a document. The terms below select passages
            # within it, so generic topic words cannot outrank a concrete facet.
            ranked = sorted(
                ((_facet_score(question, f["terms"]), f) for f in facts),
                key=lambda item: -item[0],
            )
            if ranked and ranked[0][0] > 0:
                facts = [fact for score, fact in ranked if score > 0]
        for fact in facts:
            chunks.append(
                {
                    "chunk_id": "topic-" + fact["id"],
                    "topic_id": topic["id"],
                    "domain": topic.get("domain", "medical"),
                    "file_path": "topic/" + fact["id"] + ".md",
                    "content": fact["quote"],
                    "explanation": fact["explanation"],
                    "section": fact["section"],
                    "locator": fact.get("locator"),
                    "passage": fact.get("passage"),
                    "answer_policy": topic.get("answer_policy"),
                    "retrieval_terms": fact.get("terms", []),
                    "region": topic.get("region"),
                    **topic["source"],
                    "scope": topic["scope"],
                    "review_status": topic.get("review_status", data["review_status"]),
                    "usage_conditions": topic.get("usage_conditions", data["usage_conditions"]),
                    "provenance_method": "attributed_official_excerpt",
                    "content_sha256": hashlib.sha256(
                        fact["quote"].encode()
                    ).hexdigest(),
                }
            )
    return chunks


def topic_prompt(
    question: str, *, include_family: bool = True, rank_family: bool = True,
    budget: int = 8,
) -> tuple[str, list[dict[str, Any]]]:
    """Render separate attributed excerpts; a source presence is not verification."""
    chunks = [c for c in topic_chunks(question, rank_family=rank_family)
              if include_family or c["domain"] != "family_health"]
    if rank_family:
        # Per-topic round-robin prevents a newly appended
        # topic from being starved by earlier alias matches.
        groups: dict[str, list[dict[str, Any]]] = {}
        for chunk in chunks:
            groups.setdefault(chunk["topic_id"], []).append(chunk)
        chunks = []
        groups = dict(sorted(groups.items(), key=lambda pair: (
            -int(any(c.get("answer_policy") == "curated_explanations" for c in pair[1])),
            -max(_facet_score(question, c.get("retrieval_terms", [])) for c in pair[1]),
            -int(not re.search("美国|FDA|United States", question, re.IGNORECASE)
                 and any(c.get("region") == "CN" for c in pair[1])),
        )))
        while groups and len(chunks) < budget:
            for key in list(groups):
                chunks.append(groups[key].pop(0))
                if not groups[key]:
                    del groups[key]
                if len(chunks) == budget:
                    break
    chunks = chunks[:budget]
    _, notes = topic_selection(question)
    if not chunks:
        return escape_prompt_text(chr(10).join(notes)), []
    lines = [
        "已核对出处的专题短摘录（未完成医学专业复核）：",
        "仅回答资料覆盖内容，保留条件；资料冲突时说明出处差异，不按优先级决定医学真伪。引用使用精确 [来源: topic/条目ID.md]。",
        "把引用紧跟在所依据的句子末尾。优先简明回答用户所问，不复述无关的医学或个人营养处方提示。",
    ]
    lines.extend(notes)
    for chunk in chunks:
        lines.extend(
            [
                f"[来源: {chunk['file_path']}] {chunk['title']} / {chunk['section']}"
                + (f" / {chunk['locator']}" if chunk.get("locator") else ""),
                chunk.get("passage") or chunk["content"],
                "项目中文解释（非官方译文）：" + chunk["explanation"],
                "适用限制：" + chunk["scope"],
            ]
        )
    return escape_prompt_text(chr(10).join(lines)), chunks


def topic_catalog_rows() -> list[dict[str, Any]]:
    """Expose attributed topic-source records in the normal source inventory."""
    data = topic_data()
    return [
        {
            "id": "topic/" + topic["id"],
            **copy.deepcopy(topic["source"]),
            "entity_type": "topic",
            "source_description": "Source: " + topic["source"]["institution"] + "; unchanged short excerpts with project explanations",
            "curated_updated_at": topic["source"]["accessed_at"],
            "usage_conditions": topic.get("usage_conditions", data["usage_conditions"]),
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
        relations = topic.get("relations", []) + [
            {"subject": topic["title"], "relation": f["relation"]["predicate"],
             "object": f["relation"]["object"], "fact_id": f["id"],
             "meaning": f["relation"]["condition"], "population": f["relation"]["population"]}
            for f in topic["facts"] if "relation" in f
        ]
        for relation in relations:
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
    relations = topic_relations()
    installed_ids = {f["id"] for topic in topic_data()["topics"] for f in topic["facts"]}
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
                        for r in relations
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
    for source in previous.get("sources", []):
        removed = sorted(f["id"] for f in source.get("facts", []) if f["id"] not in installed_ids)
        if removed:
            impact.append({"topic_id": source.get("topic_id"), "removed_fact_ids": removed,
                           "action": "Do not reuse retired facts without checking the new source."})
    return impact


def topic_reading(question: str) -> dict[str, Any]:
    """Return curated reading, not a paraphrase of a generated/personal answer."""
    from src.medical_core.safety import SafetyChecker

    if SafetyChecker().check(question).level.value in {
        "blocked",
        "emergency",
        "restricted",
    }:
        return {
            "schema_version": "1.0",
            "topics": [],
            "relations": [],
            "coverage_notes": [],
        }
    paths = {c["file_path"] for c in topic_chunks(question, rank_family=False)}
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
        "coverage_notes": topic_selection(question)[1],
        "topics": topics,
        "relations": [
            r for r in topic_relations() if "topic/" + r["fact_id"] + ".md" in paths
        ],
    }
