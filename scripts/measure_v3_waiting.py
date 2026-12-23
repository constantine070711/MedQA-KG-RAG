"""Measure actual API queue/first-feedback behavior with isolated synthetic dependencies."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.runtime import AgentRuntime
from api.schemas import ChatRequest


class DelayedAgent:
    """Fixed artificial generation delay isolates queue behavior, not model speed."""

    async def astream_state(
        self, question: str, **kwargs: Any
    ) -> AsyncIterator[dict[str, Any]]:
        yield {"safety_check": {"safety_level": "safe"}}
        await asyncio.sleep(0.12)
        yield {
            "finalize": {
                "final_response": {
                    "question": question,
                    "answer": "Synthetic timing response",
                    "safety_level": "safe",
                }
            }
        }


async def measure() -> dict[str, Any]:
    """Run three concurrent normal requests plus an urgent bypass."""
    runtime = AgentRuntime(DelayedAgent(), chunk_delay=0)

    async def one(question: str) -> dict[str, Any]:
        started = time.perf_counter()
        events = []
        async for chunk in runtime.stream(ChatRequest(question=question)):
            value = json.loads(chunk[6:])
            events.append(
                {
                    "type": value["type"],
                    "stage": value.get("stage"),
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                }
            )
        return {"question": question, "events": events}

    with patch("api.runtime.log_run"):
        requests = await asyncio.gather(
            *(one("普通知识等待测试 " + str(i)) for i in range(3)),
            one("奶奶突然叫不醒了"),
        )
    return {
        "date_utc": datetime.now(UTC).isoformat(),
        "requests": requests,
        "limitations": [
            "Actual runtime/SSE with synthetic 120ms generation; not a real model throughput benchmark.",
            "No production database or cache writes.",
        ],
    }


def main() -> None:
    """Preserve each timing run in a new output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(asyncio.run(measure()), file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
