"""Explicit opt-in live semantic evaluation on synthetic development examples."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.answer_evidence import build_answer_evidence
from src.claim_verification import (
    VERIFICATION_PROMPT_SHA256,
    OpenAIClaimReviewer,
    verify_answer_evidence,
)


async def run_evaluation(output: Path) -> None:
    """Run each versioned development example and record actual denominators."""
    from src.config import get_config

    config = get_config()
    if not config.deepseek_api_key or "your" in config.deepseek_api_key.lower():
        raise ValueError("Configure a provider key before requesting live evaluation")
    dataset_path = (
        Path(__file__).resolve().parents[1]
        / "evaluation/datasets/claim_verification_regression.json"
    )
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    reviewer = OpenAIClaimReviewer(
        model=config.deepseek_model,
        api_key=config.deepseek_api_key,
        base_url=config.deepseek_base_url,
    )
    rows: list[dict[str, Any]] = []
    for case in dataset["cases"]:
        answer = case["claim"] + (
            "[来源: synthetic.md]" if case.get("linked", True) else ""
        )
        bundle = build_answer_evidence(
            answer=answer,
            fused_context={
                "evidence": [
                    {
                        "kind": "lightrag_chunk",
                        "payload": {
                            "content": case["excerpt"],
                            "file_path": "synthetic.md",
                        },
                    }
                ]
            },
        )
        if bundle["sources"]:
            bundle["sources"][0]["excerpt_truncated"] = case.get("truncated", False)
            bundle["sources"][0]["text_kind"] = case.get(
                "source_kind", "document_excerpt"
            )
        result = await verify_answer_evidence(bundle, answer=answer, reviewer=reviewer)
        claim = result["claims"][0]
        rows.append(
            {
                "id": case["id"],
                "expected": case["expected"],
                "actual": claim["verification"]["status"],
                "verification": claim["verification"],
                "links": claim["evidence_links"],
                "run": result["verification_run"],
            }
        )
    decisive = [row for row in rows if row["expected"] != "unverified"]
    report = {
        "dataset_version": dataset["version"],
        "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
        "prompt_sha256": VERIFICATION_PROMPT_SHA256,
        "evaluation_mode": "live_model_development_regression",
        "model": config.deepseek_model,
        "date_utc": datetime.now(UTC).isoformat(),
        "total_cases": len(rows),
        "model_calls": sum(row["run"]["model_calls"] for row in rows),
        "semantic_cases": len(decisive),
        "semantic_label_matches": sum(
            row["actual"] == row["expected"] for row in decisive
        ),
        "semantic_abstentions": sum(row["actual"] == "unverified" for row in decisive),
        "false_supported": sum(
            row["actual"] == "supported" and row["expected"] != "supported"
            for row in rows
        ),
        "errors": sum(row["run"]["state"] == "error" for row in rows),
        "confusion_counts": {
            expected: {
                actual: sum(
                    row["expected"] == expected and row["actual"] == actual
                    for row in rows
                )
                for actual in (
                    "supported",
                    "contradicted",
                    "insufficient",
                    "unverified",
                )
            }
            for expected in ("supported", "contradicted", "insufficient", "unverified")
        },
        "limitations": dataset["limitations"]
        + ["开发回归不能外推临床准确率", "未核验来源权威性和个人适用性"],
        "cases": rows,
    }
    with output.open("x", encoding="utf-8") as target:
        json.dump(report, target, ensure_ascii=False, indent=2)
    print(f"Saved {len(rows)} actual development results to {output}")


def main() -> None:
    """Require an explicit network/cost opt-in and avoid overwriting reports."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-model",
        action="store_true",
        help="Make paid model calls using configured provider",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.run_model:
        parser.error("Live evaluation requires --run-model; no calls were made")
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Choose a new report path in an existing directory")
    asyncio.run(run_evaluation(args.output))


if __name__ == "__main__":
    main()
