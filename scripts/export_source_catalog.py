"""Export the installed curated source inventory without querying models or DBs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.source_catalog import catalog_response


def main() -> None:
    """Write an explicit source snapshot for review, preserving unknown fields."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/source-catalog.json"))
    args = parser.parse_args()
    data = catalog_response()
    args.output.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8"
    )
    print(f"Exported {len(data['sources'])} curated file records to {args.output}")


if __name__ == "__main__":
    main()
