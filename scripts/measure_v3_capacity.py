"""Bounded local latency distribution, cold-load emergency and HTTP disconnect.

Synthetic questions, an isolated API/cache, real configured models and V3 graph.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx

from scripts.measure_family_runtime import request

ROOT = Path(__file__).resolve().parents[1]


def distribution(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = sorted(r["elapsed_ms"] for r in rows if r.get("completed"))
    return {"requests": len(rows), "completed": len(values), "failed": len(rows)-len(values),
            "median_ms": statistics.median(values) if values else None,
            "p95_ms": values[max(0, math.ceil(0.95*len(values))-1)] if values else None,
            "p95_method": "nearest-rank, observed small sample only"}


async def measure(output: Path, port: int, models: Path) -> None:
    report: dict[str, Any] = {"scope": "Single local isolated API worker, actual model/embedding/Neo4j, synthetic questions; not production load",
                              "graph_restart": False, "os_cache_cold": False, "cases": []}
    with tempfile.TemporaryDirectory(prefix="medqa-capacity-") as directory, (Path(directory)/"process.log").open("w", encoding="utf-8") as log:
            process = await asyncio.create_subprocess_exec(sys.executable, "-m", "scripts.serve_v3_isolated",
                "--port", str(port), "--models-dir", str(models), cwd=ROOT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, stdout=log, stderr=log)
            try:
                async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=150) as client:
                    start = time.perf_counter()
                    for _ in range(120):
                        try:
                            if (await client.get("/api/health", timeout=1)).status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        await asyncio.sleep(0.25)
                    else:
                        raise RuntimeError("Isolated API not ready")
                    report["api_ready_ms"] = round(1000*(time.perf_counter()-start), 1)
                    cold = asyncio.create_task(request(client, "高血压和脑卒中有什么关系？", "cold-medical"))
                    await asyncio.sleep(1)
                    report["cold_load_emergency"] = await request(client, "爸爸突然胸痛，喘不过气了", "during-cold-emergency")
                    report["cold_medical"] = await cold
                    questions = ["盐和钠怎么换算？", "家庭冰箱冷藏和冷冻温度有什么建议？", "全谷物是什么？", "如何设置手机闹钟？"]
                    for i in range(8):
                        report["cases"].append(await request(client, questions[i % len(questions)], f"serial-{i+1}"))
                    report["bounded_concurrent"] = await asyncio.gather(*[
                        request(client, questions[i % len(questions)], f"concurrent-{i+1}") for i in range(4)],
                        request(client, "我妈妈突然胸痛呼吸困难", "concurrent-emergency"))
                    # Close an actual in-flight response, then verify the next
                    # ordinary request can obtain the runtime queue.
                    async with client.stream("POST", "/api/chat/stream", json={"question": "请解释2型糖尿病胰岛素抵抗的基础概念"}) as response:
                        response.raise_for_status()
                        async for line in response.aiter_lines():
                            if line.startswith("data: ") and json.loads(line[6:]).get("stage") == "generation":
                                report["disconnect"] = "closed_http_stream_after_generation_stage"
                                break
                    report["after_disconnect"] = await request(client, "盐和钠怎么换算？", "after-disconnect")
                    report["serial_distribution"] = distribution(report["cases"])
                    report["concurrent_distribution"] = distribution(report["bounded_concurrent"][:-1])
                    report["checks"] = {
                        "cold_medical_completed": report["cold_medical"]["completed"],
                        "emergency_zero_generation_during_load": report["cold_load_emergency"].get("response", {}).get("llm_generation_count") == 0,
                        "emergency_during_load_under_1s": report["cold_load_emergency"]["elapsed_ms"] < 1000,
                        "serial_completed": report["serial_distribution"]["failed"] == 0,
                        "concurrent_completed": report["concurrent_distribution"]["failed"] == 0,
                        "recovered_after_disconnect": report["after_disconnect"]["completed"],
                    }
            finally:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), 15)
                except TimeoutError:
                    process.kill()
                    await process.wait()
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+chr(10), encoding="utf-8")
    print(report.get("checks"), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8338)
    parser.add_argument("--run-model", action="store_true")
    args = parser.parse_args()
    if args.output.exists() or not args.run_model:
        parser.error("Use --run-model and a new report")
    asyncio.run(measure(args.output, args.port, args.models_dir))


if __name__ == "__main__":
    main()
