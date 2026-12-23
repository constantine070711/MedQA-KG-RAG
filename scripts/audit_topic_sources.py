"""Check official quote presence and relation impacts without changing a database."""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import sys
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.knowledge_topics import source_change_impact, topic_data, topic_relations


class PageText(HTMLParser):
    """Keep inline linked words next to punctuation; separate block elements."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"p", "div", "li", "h1", "h2", "h3", "br", "section"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        self.handle_starttag(tag, [])


def main() -> None:
    """Write link checks, exact quote matches and source-to-relation dependencies."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check-live", action="store_true")
    parser.add_argument(
        "--compare", type=Path, help="Previous audit snapshot for update-impact review"
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output path")
    rows = []
    for topic in topic_data()["topics"]:
        row = {
            "topic_id": topic["id"],
            "source": topic["source"],
            "url": topic["source"]["url"],
            "state": "not_checked",
            "facts": [],
        }
        if args.check_live:
            import requests

            response = requests.get(row["url"], timeout=25)
            row["http_status"] = response.status_code
            response.raise_for_status()
            markup = response.content.decode("utf-8")
            page = PageText()
            page.feed(markup)
            text = html.unescape("".join(page.parts))
            text = re.sub(r"\s+", " ", text)
            row["state"] = "checked"
        row["facts"] = [
            {
                "id": fact["id"],
                "quote_found": fact["quote"] in text if args.check_live else None,
                "quote_sha256": hashlib.sha256(fact["quote"].encode()).hexdigest(),
            }
            for fact in topic["facts"]
        ]
        rows.append(row)
    root = Path(__file__).resolve().parents[1]
    with (root / "data/entities/relations.csv").open(encoding="utf-8-sig") as file:
        legacy = [
            r for r in csv.DictReader(file) if r["subject"] in {"高血压", "2型糖尿病"}
        ]
    report = {
        "date_utc": datetime.now(UTC).isoformat(),
        "sources": rows,
        "relations": topic_relations(),
        "change_impact": source_change_impact(
            json.loads(args.compare.read_text(encoding="utf-8"))
        )
        if args.compare
        else None,
        "text_extraction": "HTML parsed with block boundaries; inline tags preserve adjoining punctuation; whitespace collapsed.",
        "legacy_relations": [
            {**r, "review_status": "placeholder_or_unsourced"} for r in legacy
        ],
        "limitations": [
            "No Neo4j writes were made; existing DB edges are not retroactively verified.",
            "An updated quote fingerprint invalidates the associated relation and topic examples for review.",
        ],
    }
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
