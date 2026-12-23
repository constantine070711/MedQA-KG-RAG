"""Exercise real local HTTP cancellation, source-check repetition and vision."""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import time
from pathlib import Path
from typing import Any

import httpx


async def run(base: str) -> dict[str, Any]:
    """Use public synthetic statements and an image with a known test token."""
    records: dict[str, Any] = {
        "scope": "Real isolated HTTP API and configured providers; no clinical evaluation"
    }
    async with httpx.AsyncClient(base_url=base, timeout=100) as client:

        async def chat(question: str) -> dict[str, Any]:
            started = time.perf_counter()
            events = []
            async with client.stream(
                "POST", "/api/chat/stream", json={"question": question, "mode": "naive"}
            ) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        event = json.loads(line[6:])
                        events.append(
                            {
                                "ms": round((time.perf_counter() - started) * 1000, 1),
                                "type": event["type"],
                                "stage": event.get("stage"),
                            }
                        )
                        if event["type"] == "final":
                            result = event["response"]
                            return {
                                "events": events,
                                "answer": result["answer"],
                                "neo4j_unavailable": result.get("neo4j_unavailable"),
                                "elapsed_ms": round(
                                    (time.perf_counter() - started) * 1000, 1
                                ),
                            }
            raise AssertionError("Chat did not return a final result")

        ordinary = asyncio.create_task(chat("高血压为什么需要多次测量？"))
        await asyncio.sleep(0.2)
        records["concurrent_emergency"] = await chat("奶奶突然叫不醒了")
        records["ordinary"] = await ordinary
        # Closing an active streaming socket must release the ordinary queue.
        async with client.stream(
            "POST",
            "/api/chat/stream",
            json={"question": "2型糖尿病的胰岛素抵抗是什么意思？", "mode": "naive"},
        ) as response:
            async for line in response.aiter_lines():
                if (
                    line.startswith("data: ")
                    and json.loads(line[6:]).get("stage") == "generation"
                ):
                    records["chat_cancelled_at"] = "generation"
                    break
        records["chat_after_cancel"] = await chat("高血压通常有什么症状？")

        pending = asyncio.create_task(
            client.post(
                "/api/health-claims/check",
                json={"statements": ["高血压通常没有明显症状。"]},
            )
        )
        await asyncio.sleep(0.8)
        pending.cancel()
        try:
            await pending
        except asyncio.CancelledError:
            records["health_http_cancelled"] = True
        statements = ["高血压通常没有明显症状。", "高血压一定会导致脑卒中。"]
        records["repeated_source_checks"] = []
        for _ in range(2):
            started = time.perf_counter()
            response = await client.post(
                "/api/health-claims/check", json={"statements": statements}
            )
            response.raise_for_status()
            records["repeated_source_checks"].append(
                {
                    "result": response.json(),
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            )

        from PIL import Image, ImageDraw

        image = Image.new("RGB", (700, 140), "white")
        ImageDraw.Draw(image).text(
            (30, 50), "MEDQA SYNTHETIC OCR CHECK 2468", fill="black", font_size=28
        )
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        started = time.perf_counter()
        response = await client.post(
            "/api/vision/extract",
            files={"file": ("synthetic.png", buffer.getvalue(), "image/png")},
        )
        response.raise_for_status()
        records["vision"] = {
            "result": response.json(),
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
        }
        assert "2468" in response.json()["text"]
    records["limits"] = [
        "Client cancellation and successful recovery are observed over HTTP; server operation cancellation is separately unit-tested.",
        "Cancellation cannot undo requests already accepted by an external provider; synchronous graph reads may finish in their worker thread.",
        "Two repeated batches plus the earlier baseline are development observations, not clinical accuracy or a latency distribution.",
    ]
    return records


def main() -> None:
    """Require an explicit provider flag, loopback target and new artifact path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-model", action="store_true")
    parser.add_argument("--base", default="http://127.0.0.1:8330")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if (
        not args.run_model
        or args.output.exists()
        or not args.base.startswith("http://127.0.0.1:")
    ):
        parser.error("Use --run-model, isolated loopback and a new output path")
    result = asyncio.run(run(args.base))
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
