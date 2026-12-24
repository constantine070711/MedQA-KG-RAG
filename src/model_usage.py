"""Opt-in model usage receipts without prompts, keys, URLs or responses."""
from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class UsageReceipt:
    """Accept the token tracker callback supported by the installed adapter."""

    def __init__(self, model: str, operation: str, upstream: Any = None) -> None:
        self.model = model
        self.operation = operation
        self.upstream = upstream
        self.started = time.perf_counter()
        self.usage: list[dict[str, Any]] = []

    def add_usage(self, counts: dict[str, Any]) -> None:
        if self.upstream is not None:
            self.upstream.add_usage(counts)
        self.usage.append({key: value for key, value in counts.items()
                           if key in {"prompt_tokens", "completion_tokens", "total_tokens"}
                           and isinstance(value, int) and not isinstance(value, bool) and value >= 0})

    def finish(self, success: bool) -> None:
        """Write one adapter-call receipt; missing provider usage stays null."""
        target = os.getenv("MEDQA_MODEL_USAGE_LOG")
        if not target:
            return
        row = {
            "at": datetime.now(UTC).isoformat(), "model": self.model, "operation": self.operation,
            "elapsed_ms": round(1000 * (time.perf_counter() - self.started), 2), "success": success,
            "provider_usage_reported": bool(self.usage),
            "tokens": {key: sum(u.get(key, 0) for u in self.usage)
                       for key in ("prompt_tokens", "completion_tokens", "total_tokens")} if self.usage else None,
            "scope": "adapter invocation; internal retries/cache hits are not independent billable-call counts",
        }
        try:
            with Path(target).open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            # Optional measurements cannot break a user answer.
            return
