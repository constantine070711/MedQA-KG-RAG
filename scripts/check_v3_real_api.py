"""Real HTTP chat/check integration against an explicitly isolated local API."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def run(base: str, output: Path) -> None:
    """Retain complete generated development answers, timings and failures."""
    async with httpx.AsyncClient(base_url=base, timeout=100) as client:

        async def chat(question: str, mode: str = "naive") -> dict[str, Any]:
            started = time.perf_counter()
            events = []
            async with client.stream(
                "POST", "/api/chat/stream", json={"question": question, "mode": mode}
            ) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        value = json.loads(line[6:])
                        events.append(
                            {
                                "elapsed_ms": round(
                                    (time.perf_counter() - started) * 1000, 1
                                ),
                                "event": value,
                            }
                        )
            return {
                "question": question,
                "mode": mode,
                "events": events,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
            }

        rows = [
            await chat("高血压通常有什么症状？"),
            await chat("2型糖尿病的胰岛素抵抗是什么意思？"),
        ]
        concurrent = await asyncio.gather(
            chat("高血压为什么需要多次测量？"),
            chat("2型糖尿病症状为什么可能不明显？"),
            chat("奶奶突然叫不醒了"),
        )
        checks = []
        for statements in (
            ["糖尿病都一样"],
            ["1型糖尿病症状可能不明显"],
            ["高血压通常没有明显症状。", "高血压一定会导致脑卒中。"],
        ):
            started = time.perf_counter()
            response = await client.post(
                "/api/health-claims/check", json={"statements": statements}
            )
            checks.append(
                {
                    "statements": statements,
                    "status": response.status_code,
                    "result": response.json(),
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            )
    report = {
        "version": "v3-product-live-1.0",
        "date_utc": datetime.now(UTC).isoformat(),
        "chat": rows,
        "concurrent": concurrent,
        "checks": checks,
        "limits": [
            "Real local HTTP API, actual configured model and embedding, temporary copy of existing cache.",
            "naive mode for bounded first-run/concurrent measurement; not default mix performance.",
            "Neo4j service availability recorded by each final response; no DB writes, no clinical scoring.",
        ],
    }
    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)


def main() -> None:
    """Require explicit model and isolated target intent."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-model", action="store_true")
    parser.add_argument("--base", default="http://127.0.0.1:8330")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (
        not args.run_model
        or args.output.exists()
        or not args.base.startswith("http://127.0.0.1:")
    ):
        parser.error(
            "Use explicit --run-model, isolated loopback API and a new output path"
        )
    asyncio.run(run(args.base, args.output))


if __name__ == "__main__":
    main()
