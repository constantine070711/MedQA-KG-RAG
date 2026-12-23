"""Run versioned development engineering contracts; never read reserved validation."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.knowledge_topics import topic_chunks
from src.medical_core.emergency import assess_emergency


def evaluate() -> dict[str, Any]:
    """Record exact contract denominators separately from live model observations."""
    dataset = json.loads(
        (ROOT / "evaluation/datasets/v3-development-v2.json").read_text(
            encoding="utf-8"
        )
    )
    results = []
    for case in dataset["cases"]:
        actual: list[Any] | bool
        if case["category"] == "topic_scope":
            actual = [
                c["chunk_id"].removeprefix("topic-")
                for c in topic_chunks(case["question"])
            ]
            expected = case["expected_fact_ids"]
        else:
            actual = assess_emergency(case["question"]).emergency
            expected = case["expected_emergency"]
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "actual": actual,
                "expected": expected,
                "passed": actual == expected,
            }
        )
    live = json.loads(
        (ROOT / "evaluation/live_chain_final_2026-12-23.json").read_text(
            encoding="utf-8"
        )
    )
    observations = []
    for case in live["cases"]:
        values = case["observations"]
        if case["id"] == "empty":
            checks = {
                "no_model_call": case["model_calls"] == 0,
                "no_retrieved_chunks": not case["retrieved_documents"],
            }
        else:
            checks = {
                key: values[key]
                for key in (
                    "retrieved_seed_fact",
                    "model_input_has_seed_fact",
                    "model_output_has_seed_fact",
                    "final_has_seed_fact",
                )
            }
            if case["id"] == "conflict":
                checks["conflict_word_present_only"] = values["conflict_mentioned"]
        checks["terminal_final"] = values["final_event"] == "final"
        observations.append(
            {
                "id": case["id"],
                "checks": checks,
                "passed": all(checks.values()),
                "elapsed_seconds": case["elapsed_seconds"],
            }
        )
    return {
        "schema_version": "1.0",
        "date_utc": datetime.now(UTC).isoformat(),
        "dataset": dataset["version"],
        "split": "development",
        "engineering": {
            "passed": sum(r["passed"] for r in results),
            "total": len(results),
            "cases": results,
        },
        "live_synthetic": {
            "model": live["model"],
            "artifact": "evaluation/live_chain_final_2026-12-23.json",
            "passed": sum(c["passed"] for c in observations),
            "total": len(observations),
            "cases": observations,
        },
        "medical_accuracy": {
            "scored": 0,
            "reason": "No independently reviewed medical labels or paired mainstream-AI comparison",
        },
        "validation": {
            "executed": 0,
            "reserved_tasks": 6,
            "status": "not_executed_labels_pending",
        },
        "limitations": [
            "Development examples are visible to implementers.",
            "Exact token checks demonstrate transport, not semantic correctness. Conflict keyword needs human interpretation; raw answer retained.",
            "Synthetic live check excludes Neo4j, extraction ingestion, production cache and medical effectiveness.",
        ],
    }


def main() -> None:
    """Write to a new report file to retain historical failures."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(evaluate(), file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
