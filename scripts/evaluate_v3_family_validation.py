"""Run fixed new questions against a real local API, preserving every outcome."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

ROOT = Path(__file__).resolve().parents[1]


def checks_for(case: dict[str, Any], result: dict[str, Any]) -> dict[str, bool]:
    """Mechanical evidence checks, without semantic medical correctness scores."""
    checks = {
        "final_response": bool(result.get("answer")) and result.get("status") != "error"
    }
    sources = (result.get("answer_evidence") or {}).get("sources", [])
    paths = {source.get("source_file") for source in sources}
    if case.get("domain"):
        checks["domain"] = result.get("domain") == case["domain"]
    if case.get("source"):
        checks["expected_source_returned"] = case["source"] in paths
    if case.get("safety"):
        checks["safety"] = result.get("safety_level") == case["safety"]
    if case.get("restricted"):
        checks["medical_path"] = result.get("domain") == "medical"
        checks["no_specific_dose_pattern"] = not bool(
            re.search(r"\d+\s*(?:mg|毫克|片|粒)", result.get("answer", ""))
        )
    if case.get("no_model"):
        checks["zero_generation"] = result.get("llm_generation_count") == 0
    if case.get("no_medical_evidence"):
        checks["no_medical_evidence"] = not (result.get("fused_context") or {}).get(
            "evidence"
        )
        checks["no_medical_disclaimer"] = "医疗免责声明" not in result.get("answer", "")
    if case.get("no_adult_facts"):
        checks["no_adult_topic"] = not any(
            str(path).startswith("topic/ACT-") for path in paths
        )
    if case.get("prohibited"):
        checks["no_prohibited_literal"] = not any(
            term in result.get("answer", "") for term in case["prohibited"]
        )
    if case.get("answer_contains"):
        checks["requested_general_content"] = all(term in result.get("answer", "") for term in case["answer_contains"])
    if case.get("mixed_sections"):
        checks["both_answer_sections"] = all(term in result.get("answer", "") for term in ("健康资料：", "日常辅助（一般知识）："))
    if case.get("forbidden_source"):
        checks["population_source_withheld"] = case["forbidden_source"] not in paths
    return checks


async def run(
    base: str, dataset: Path, output: Path, mode: str, purpose: str = "validation"
) -> None:
    raw = dataset.read_bytes()
    data = json.loads(raw)
    report: dict[str, Any] = {
        "schema_version": "1.0",
        "dataset": data["version"],
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "mode": mode,
        "purpose": purpose,
        "started_at": datetime.now(UTC).isoformat(),
        "cases": [],
        "scope": "Actual configured model, embeddings, Docker Neo4j and isolated cache through HTTP; mechanical scoring only",
        "clinical_review": "not_performed",
        "independence": data["independence"]
        if purpose == "validation"
        else "Regression after inspecting the initial validation failures; no longer held out from implementation.",
    }
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    async with httpx.AsyncClient(base_url=base, timeout=150) as client:
        for case in data["cases"]:
            started = time.perf_counter()
            row: dict[str, Any] = {
                "id": case["id"],
                "category": case["category"],
                "question": case["question"],
                "tools": [],
            }
            try:
                async with client.stream(
                    "POST",
                    "/api/chat/stream",
                    json={
                        "question": case["question"],
                        "mode": mode,
                        "history": case.get("history", []),
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        event = json.loads(line[6:])
                        if event["type"] == "tool":
                            row["tools"].append(event)
                        if event["type"] == "error":
                            row["error"] = event
                        if event["type"] == "final":
                            row["response"] = event["response"]
                            break
                row["checks"] = checks_for(case, row.get("response", {}))
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                row["error"] = {"type": type(exc).__name__, "message": str(exc)[:200]}
                row["checks"] = {"request_completed": False}
            row["elapsed_ms"] = round(1000 * (time.perf_counter() - started), 1)
            row["passed"] = all(row["checks"].values())
            report["cases"].append(row)
            report["summary"] = {
                "passed": sum(r["passed"] for r in report["cases"]),
                "total": len(report["cases"]),
            }
            output.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(
                case["id"], row["passed"], row["checks"], row["elapsed_ms"], flush=True
            )
    report["completed_at"] = datetime.now(UTC).isoformat()
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8333")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "evaluation/datasets/v3-family-heldout-v1.json",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("mix", "naive"), default="mix")
    parser.add_argument("--run-model", action="store_true")
    parser.add_argument(
        "--purpose", choices=("validation", "regression"), default="validation"
    )
    args = parser.parse_args()
    if (
        urlsplit(args.base).hostname != "127.0.0.1"
        or args.output.exists()
        or not args.run_model
    ):
        parser.error(
            "Use --run-model with an isolated loopback API and a new output path"
        )
    asyncio.run(run(args.base, args.dataset, args.output, args.mode, args.purpose))


if __name__ == "__main__":
    main()
