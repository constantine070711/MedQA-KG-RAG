"""Explicit source withdrawal, review holds and conflict records.

No automatic source ranking can resolve a factual conflict. Review state is
operational metadata and never represents professional medical endorsement.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

PATH = Path(__file__).resolve().parents[1] / "data/topics/knowledge-governance.json"
STATES = {"active", "needs_review", "withdrawn"}


def governance_data(path: Path = PATH) -> dict[str, Any]:
    """Load and validate a complete operator-maintained governance record."""
    value: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if value.get("schema_version") != "1.0":
        raise ValueError("Unsupported knowledge governance version")
    for field in ("fact_states", "source_states"):
        if not isinstance(value.get(field), dict):
            raise TypeError("Invalid " + field)
        for key, record in value[field].items():
            if not key or record.get("state") not in STATES or not record.get("reason"):
                raise ValueError("Invalid state record: " + key)
    if not isinstance(value.get("history"), list) or not isinstance(value.get("conflicts"), list):
        raise TypeError("Invalid governance history/conflicts")
    ids: set[str] = set()
    for conflict in value["conflicts"]:
        if (not conflict.get("id") or conflict["id"] in ids
                or conflict.get("status") not in {"open", "resolved"}
                or len(set(conflict.get("fact_ids", []))) < 2
                or not conflict.get("reason")
                or (conflict["status"] == "resolved" and not conflict.get("resolution"))):
            raise ValueError("Invalid conflict record")
        ids.add(conflict["id"])
    return value


def apply_governance(data: dict[str, Any], governance: dict[str, Any]) -> dict[str, Any]:
    """Withhold held/withdrawn/conflicted facts from every serving route."""
    result = copy.deepcopy(data)
    result["governance_notes"] = []
    result["withheld_facts"] = []
    conflicted = {fid for conflict in governance["conflicts"] if conflict["status"] == "open"
                  for fid in conflict["fact_ids"]}
    topics = []
    for topic in result["topics"]:
        kept = []
        for fact in topic["facts"]:
            fact_state = governance["fact_states"].get(fact["id"], {})
            source_state = governance["source_states"].get(topic["source"]["url"], {})
            reasons = [record["reason"] for record in (fact_state, source_state)
                       if record.get("state") in {"needs_review", "withdrawn"}]
            if fact["id"] in conflicted:
                reasons.append("存在尚未解决的来源/条件冲突")
            if reasons:
                result["withheld_facts"].append({"id": fact["id"], "topic_id": topic["id"], "reasons": reasons})
            else:
                kept.append(fact)
        if len(kept) != len(topic["facts"]):
            result["governance_notes"].append({
                "aliases": topic["aliases"],
                "note": topic["title"] + "有资料已撤回、待复核或存在未解决冲突，相关事实暂不供证。",
            })
        topic["facts"] = kept
        if "relations" in topic:
            kept_ids = {fact["id"] for fact in kept}
            topic["relations"] = [relation for relation in topic["relations"] if relation["fact_id"] in kept_ids]
        if kept:
            topics.append(topic)
    result["topics"] = topics
    return result
