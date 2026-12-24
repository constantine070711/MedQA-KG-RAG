"""Measure an isolated real API, model usage and bounded local concurrency.

The process owns a copied retrieval cache and optional opt-in usage log. Never
call this a production load test or an operating-system/disk cold-start test.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]


async def request(client: httpx.AsyncClient, question: str, name: str) -> dict[str, Any]:
    """Measure visible events, not provider first-token latency."""
    start = time.perf_counter()
    row: dict[str, Any] = {"id": name, "question": question, "first_status_ms": None, "first_visible_answer_ms": None, "tools": []}
    try:
        async with client.stream("POST", "/api/chat/stream", json={"question": question, "mode": "mix"}) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                elapsed = round(1000 * (time.perf_counter() - start), 1)
                if event["type"] == "status" and row["first_status_ms"] is None:
                    row["first_status_ms"] = elapsed
                if event["type"] == "answer_delta" and row["first_visible_answer_ms"] is None:
                    row["first_visible_answer_ms"] = elapsed
                if event["type"] == "tool":
                    row["tools"].append(event)
                if event["type"] == "final":
                    row["response"] = event["response"]
                    row["timings"] = event.get("timings", {})
                    break
                if event["type"] == "error":
                    row["error"] = event
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        row["error"] = type(exc).__name__
    row["elapsed_ms"] = round(1000 * (time.perf_counter() - start), 1)
    row["completed"] = bool(row.get("response", {}).get("answer"))
    return row


async def measure(port: int, models: Path, output: Path, *, restart_graph: bool = False) -> None:
    report: dict[str, Any] = {
        "scope": "Fresh isolated API/Agent process, actual model/embeddings and existing V3 Docker; copied cache; bounded local requests",
        "cold_definition": "New Python/API/Agent process; Docker already healthy, OS/page/network caches not reset",
        "production_load_test": False, "cases": [],
    }
    if restart_graph:
        graph_start = time.perf_counter()
        restart = await asyncio.create_subprocess_exec("docker", "restart", "medqa-v3-neo4j",
                                                       stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        if await restart.wait() != 0:
            raise RuntimeError("Could not restart the named isolated V3 Docker container")
        while time.perf_counter() - graph_start < 240:
            check = await asyncio.create_subprocess_exec("docker", "inspect", "--format",
                "{{.State.Health.Status}}", "medqa-v3-neo4j", stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL)
            stdout, _ = await check.communicate()
            if stdout.strip() == b"healthy":
                break
            await asyncio.sleep(1)
        else:
            raise TimeoutError("Isolated V3 graph did not become healthy")
        report["graph_process_restart_ms"] = round(1000 * (time.perf_counter()-graph_start), 1)
        report["cold_definition"] = "New Docker Neo4j process and Python/API/Agent/embedding process; existing data and OS/page/network caches retained"
    with tempfile.TemporaryDirectory(prefix="medqa-family-perf-") as directory:
        usage = Path(directory) / "usage.jsonl"
        environment = dict(os.environ)
        environment["MEDQA_MODEL_USAGE_LOG"] = str(usage)
        environment["PYTHONIOENCODING"] = "utf-8"
        process_log = Path(directory) / "process.log"
        started = time.perf_counter()
        with process_log.open("w", encoding="utf-8") as log:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "scripts.serve_v3_isolated", "--port", str(port),
                "--web-port", str(port + 1000), "--models-dir", str(models),
                cwd=ROOT, env=environment, stdout=log, stderr=log,
            )
            try:
                async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=180) as client:
                    deadline = time.perf_counter() + 100
                    while True:
                        if process.returncode is not None:
                            raise RuntimeError("Isolated API exited during startup; inspect local process environment")
                        try:
                            health = await client.get("/api/health", timeout=1)
                            if health.status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        if time.perf_counter() >= deadline:
                            raise TimeoutError("Isolated API did not become ready")
                        await asyncio.sleep(0.2)
                    report["api_ready_ms"] = round(1000 * (time.perf_counter() - started), 1)
                    questions = [
                        ("cold-family", "中国营养标签NRV是什么？"),
                        ("warm-family", "每天喝多少水人人都一样吗？"),
                        ("first-medical-embedding", "高血压和脑卒中有什么关系？"),
                        ("warm-medical", "2型糖尿病的胰岛素抵抗是什么意思？"),
                        ("general", "电脑的2.4GHz和5GHz WiFi有什么区别？"),
                        ("source-gap", "开封后所有食品都能保存相同天数吗？"),
                    ]
                    if restart_graph:
                        questions[0], questions[2] = questions[2], questions[0]
                    for name, question in questions:
                        row = await request(client, question, name)
                        result = row.get("response", {})
                        expected = "general" if name == "general" else "medical" if "medical" in name else "family_health"
                        row["checks"] = {
                            "completed": row["completed"], "domain": result.get("domain") == expected,
                            "graph_available": not result.get("neo4j_unavailable", False),
                            "answer_not_safety_replacement": result.get("reliability_decision", {}).get("reason_code") != "UNSAFE_ANSWER_REPLACEMENT",
                        }
                        report["cases"].append(row)
                        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                        print(name, row["completed"], row["elapsed_ms"], flush=True)
                    report["concurrent"] = await asyncio.gather(
                        request(client, "蛋白质有哪些食物来源？", "ordinary-1"),
                        request(client, "剩菜应当怎么分装冷却？", "ordinary-2"),
                        request(client, "我爸爸突然胸痛，喘不过气了。", "emergency"),
                    )
                    report["summary"] = {
                        "sequential_completed": sum(r["completed"] for r in report["cases"]),
                        "sequential_total": len(report["cases"]),
                        "sequential_engineering_passed": sum(all(r["checks"].values()) for r in report["cases"]),
                        "warm_observed_median_ms": statistics.median(r["elapsed_ms"] for r in report["cases"][3:]),
                        "concurrent_completed": sum(r["completed"] for r in report["concurrent"]),
                        "concurrent_total": len(report["concurrent"]),
                        "emergency_generation_count": report["concurrent"][-1].get("response", {}).get("llm_generation_count"),
                    }
                    report["summary"]["first_answer_from_process_start_ms"] = round(
                        report["api_ready_ms"] + report["cases"][0]["elapsed_ms"]
                        + report.get("graph_process_restart_ms", 0), 1)
            finally:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=15)
                except TimeoutError:
                    process.kill()
                    await asyncio.wait_for(process.wait(), timeout=5)
                receipts = [json.loads(line) for line in usage.read_text(encoding="utf-8").splitlines()] if usage.exists() else []
                report["model_receipts"] = receipts
                report["usage"] = {
                    "adapter_invocations": len(receipts),
                    "usage_reported_invocations": sum(r["provider_usage_reported"] for r in receipts),
                    "prompt_tokens_reported": sum((r["tokens"] or {}).get("prompt_tokens", 0) for r in receipts),
                    "completion_tokens_reported": sum((r["tokens"] or {}).get("completion_tokens", 0) for r in receipts),
                    "currency_cost": None,
                    "cost_note": "Provider/account-specific prices and invoice not supplied; missing usage is not zero cost",
                }
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8335)
    parser.add_argument("--models-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-model", action="store_true")
    parser.add_argument("--restart-graph", action="store_true", help="Restart only medqa-v3-neo4j for a process-cold medical first request")
    args = parser.parse_args()
    if not args.run_model or args.output.exists() or not 1024 <= args.port <= 64500:
        parser.error("Use --run-model, a new report and a nonprivileged isolated port")
    asyncio.run(measure(args.port, args.models_dir, args.output, restart_graph=args.restart_graph))


if __name__ == "__main__":
    main()
