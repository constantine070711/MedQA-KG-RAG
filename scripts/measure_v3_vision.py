"""Time configured vision using a generated nonmedical image, never patient data."""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def measure() -> dict[str, Any]:
    """Attempt one real provider call with bounded wait and retained failure type."""
    from openai import AsyncOpenAI
    from PIL import Image, ImageDraw

    from src.config import get_config
    from src.vision_client import VisionClient, VisionError

    config = get_config()
    image = Image.new("RGB", (700, 140), "white")
    ImageDraw.Draw(image).text(
        (30, 50), "MEDQA SYNTHETIC OCR CHECK 2468", fill="black", font_size=28
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    started = time.perf_counter()
    report: dict[str, Any] = {
        "date_utc": datetime.now(UTC).isoformat(),
        "image_content": "MEDQA SYNTHETIC OCR CHECK 2468",
        "model": config.vision_model,
        "patient_data": False,
        "limitations": [
            "One generated English image; not medical OCR accuracy or latency distribution.",
            "No local OCR language download timing in this script.",
        ],
    }
    if not VisionClient(config).configured:
        report["state"] = "not_configured"
        return report
    async with AsyncOpenAI(
        api_key=config.vision_api_key,
        base_url=config.vision_base_url,
        timeout=25,
        max_retries=0,
    ) as client:
        try:
            result = await asyncio.wait_for(
                VisionClient(config, client).extract_text(
                    buffer.getvalue(), "image/png"
                ),
                timeout=26,
            )
            report.update(
                state="completed",
                returned_text=result.text,
                exact_test_token="2468" in result.text,
            )
        except (VisionError, TimeoutError) as exc:
            report.update(state="failed", error_type=type(exc).__name__)
    report["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return report


def main() -> None:
    """Require explicit provider intent; always preserve new output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-model", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.run_model or args.output.exists():
        parser.error("Use --run-model and a new output path")
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(asyncio.run(measure()), file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
