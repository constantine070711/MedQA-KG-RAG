"""Inspect/update review states and check public source versions without a model.

Writes affect the checked-out source package only. Rebuild the V3 Docker package
and restart the app after changes. This tool never writes the old medical DB.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scripts.audit_topic_sources import PageText
from src.knowledge_governance import PATH, STATES, governance_data
from src.knowledge_topics import (
    EXTENDED_PATH,
    FAMILY_PATH,
    NUTRITION_PATH,
    PRACTICAL_PATH,
)
from src.knowledge_topics import PATH as CORE_PATH


def raw_topics() -> list[dict[str, Any]]:
    """Include withdrawn records so operators can inspect or restore them."""
    return [t for path in (CORE_PATH, FAMILY_PATH, NUTRITION_PATH, EXTENDED_PATH, PRACTICAL_PATH)
            for t in json.loads(path.read_text(encoding="utf-8"))["topics"]]


def inspect_package(topics: list[dict[str, Any]]) -> dict[str, Any]:
    """Report exact duplicates and conditional variants, never infer a conflict."""
    by_quote: dict[str, list[str]] = defaultdict(list)
    by_relation: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    for topic in topics:
        for fact in topic["facts"]:
            if fact["id"] in seen:
                raise ValueError("Duplicate fact ID: " + fact["id"])
            seen.add(fact["id"])
            by_quote[hashlib.sha256(fact["quote"].encode()).hexdigest()].append(fact["id"])
            if relation := fact.get("relation"):
                key = json.dumps([topic["id"], relation["predicate"], relation["object"]], ensure_ascii=False)
                by_relation[key].append({"id": fact["id"], "population": relation["population"], "condition": relation["condition"]})
    return {"topic_count": len(topics), "fact_count": len(seen),
            "duplicate_quote_groups": [v for v in by_quote.values() if len(v) > 1],
            "conditional_variants": [v for v in by_relation.values() if len(v) > 1],
            "note": "Duplicate wording is not automatic equivalence or conflict. Different conditions and sources remain separate."}


def change_state(current: dict[str, Any], *, facts: set[str], urls: set[str], action: str,
                 target: str, reason: str, actor: str, fact_ids: list[str] | None = None) -> dict[str, Any]:
    """Apply one auditable explicit operator decision, never clinical approval."""
    if not reason.strip() or not actor.strip():
        raise ValueError("Reason and actor are required")
    value = copy.deepcopy(current)
    event = {"at": datetime.now(UTC).isoformat(), "actor": actor, "action": action, "target": target, "reason": reason}
    if action in STATES:
        if target in facts:
            field = "fact_states"
        elif target in urls:
            field = "source_states"
        else:
            raise ValueError("Unknown fact ID or exact source URL")
        value[field][target] = {"state": action, "reason": reason, "at": event["at"], "actor": actor}
    elif action == "open-conflict":
        if not fact_ids or len(set(fact_ids)) < 2 or not set(fact_ids) <= facts:
            raise ValueError("A conflict needs at least two existing distinct fact IDs")
        if any(c["id"] == target for c in value["conflicts"]):
            raise ValueError("Conflict ID already exists")
        value["conflicts"].append({"id": target, "fact_ids": sorted(set(fact_ids)), "status": "open", "reason": reason, "opened_at": event["at"]})
    elif action == "resolve-conflict":
        matches = [c for c in value["conflicts"] if c["id"] == target and c["status"] == "open"]
        if len(matches) != 1:
            raise ValueError("Unknown or already resolved conflict")
        matches[0].update(status="resolved", resolution=reason, resolved_at=event["at"], actor=actor)
    else:
        raise ValueError("Unknown action")
    value["history"].append(event)
    return value


def check_sources(topics: list[dict[str, Any]]) -> dict[str, Any]:
    """Fetch each source once, report missing quotes/version hints without auto-approval."""
    import httpx

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for topic in topics:
        grouped[topic["source"]["url"]].extend(topic["facts"])
    rows = []
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        for url, facts in grouped.items():
            row: dict[str, Any] = {"url": url, "fact_ids": [f["id"] for f in facts]}
            try:
                response = client.get(url)
                row["http_status"] = response.status_code
                row["html_sha256"] = hashlib.sha256(response.content).hexdigest()
                response.raise_for_status()
                page = PageText()
                page.feed(response.content.decode("utf-8"))
                text = re.sub(r"\s+", " ", html.unescape("".join(page.parts)))
                row["missing_quote_ids"] = [f["id"] for f in facts if f["quote"] not in text]
                row["state"] = "needs_review" if row["missing_quote_ids"] else "quotes_present_version_review_required"
                # Date snippets are review hints, never an automatic version update.
                row["date_hints"] = sorted(set(re.findall(r"(?:20\d{2}[-/年]\d{1,2}[-/月]\d{1,2})", text)))[:30]
            except (httpx.HTTPError, UnicodeError, ValueError) as exc:
                row.update(state="unavailable_needs_review", error=type(exc).__name__)
            rows.append(row)
    return {"checked_at": datetime.now(UTC).isoformat(), "sources": rows,
            "policy": "Read-only source check; no facts, review states or versions were automatically changed."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inspect", "check-sources", *sorted(STATES), "open-conflict", "resolve-conflict"))
    parser.add_argument("--target", default="")
    parser.add_argument("--fact-ids", nargs="*")
    parser.add_argument("--reason", default="")
    parser.add_argument("--actor", default="")
    parser.add_argument("--registry", type=Path, default=PATH)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    topics = raw_topics()
    if args.action in {"inspect", "check-sources"}:
        report = inspect_package(topics) if args.action == "inspect" else check_sources(topics)
        if args.output:
            if args.output.exists():
                parser.error("Use a new report path")
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    try:
        value = change_state(governance_data(args.registry), facts={f["id"] for t in topics for f in t["facts"]},
                             urls={t["source"]["url"] for t in topics}, action=args.action, target=args.target,
                             reason=args.reason, actor=args.actor, fact_ids=args.fact_ids)
    except (ValueError, TypeError) as exc:
        parser.error(str(exc))
    temporary = args.registry.with_suffix(".pending.json")
    if temporary.exists():
        parser.error("A pending governance file already exists; inspect it first")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    governance_data(temporary)
    temporary.replace(args.registry)
    print("Recorded. Rebuild the V3 graph package and restart the app; archived graph releases remain preserved.")


if __name__ == "__main__":
    main()
