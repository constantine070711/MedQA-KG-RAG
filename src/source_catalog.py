"""Local source inventory and exact-content provenance, without authority inference."""

from __future__ import annotations

import copy
import hashlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_MISSING = {"", "unknown", "unknown_source", "none", "null", "n/a"}


def _scalar(front: str, key: str) -> str | None:
    match = re.search(rf"(?m)^{re.escape(key)}:[ \t]*([^\n]*)$", front)
    value = match[1].strip().strip('"').strip("'") if match else ""
    return value if value.lower() not in _MISSING else None


def scan_sources(root: Path = _ROOT) -> list[dict[str, Any]]:
    """Inventory actual curated Markdown files; unknown book/authority fields stay null."""
    rows: list[dict[str, Any]] = []
    for path in sorted((root / "data/raw").rglob("*.md")):
        content = path.read_text(encoding="utf-8")
        parts = content.split("---", 2) if content.startswith("---") else []
        front = parts[1] if len(parts) == 3 else ""
        title = _scalar(front, "name") or path.stem
        metadata = {
            key: _scalar(front, key)
            for key in ("institution", "version", "published_at", "url")
        }
        row = {
            "id": path.relative_to(root).as_posix(),
            "title": title,
            **metadata,
            "source_description": _scalar(front, "source"),
            "entity_type": _scalar(front, "entity_type"),
            "curated_updated_at": _scalar(front, "updated_date"),
            "usage_conditions": _scalar(front, "license"),
            "applicability": "一般医学知识学习，未判断个人诊疗适用性",
            "review_status": "not_professionally_reviewed",
            "link_status": "not_checked" if metadata["url"] else "missing",
            "content_sha256": hashlib.sha256(content.strip().encode()).hexdigest(),
            "missing_fields": [key for key, value in metadata.items() if not value],
        }
        rows.append(row)
    return rows


@lru_cache(maxsize=1)
def source_catalog() -> tuple[dict[str, Any], ...]:
    """Cache the installed file inventory until API restart."""
    from src.knowledge_topics import topic_catalog_rows

    return tuple(scan_sources() + topic_catalog_rows())


def catalog_response() -> dict[str, Any]:
    """Return source facts with explicit scope; this is not a live DB inventory."""
    return {
        "schema_version": "1.0",
        "scope": "curated_files_and_attributed_topics",
        "sources": copy.deepcopy(list(source_catalog())),
        "limitations": [
            "盘点当前发布目录的人工整理文档及官方出处专题，不代表实时数据库已索引范围。",
            "整理日期不是医学原始资料的发布日期。来源与使用条件沿用文件声明，未完成权威性或授权复核。",
            "扩展实验库未接入默认运行，不列为已核实的医学原文。",
        ],
    }


def enrich_source_provenance(context: dict[str, Any]) -> dict[str, Any]:
    """Restore missing chunk paths only by unique full-text equality, never basename."""
    result = copy.deepcopy(context)
    evidence = result.get("evidence")
    if not isinstance(evidence, list):
        return result
    by_hash: dict[str, list[dict[str, Any]]] = {}
    for row in source_catalog():
        by_hash.setdefault(row["content_sha256"], []).append(row)
    for item in evidence:
        if not isinstance(item, dict) or item.get("kind") != "lightrag_chunk":
            continue
        payload = item.get("payload")
        if not isinstance(payload, dict) or not isinstance(payload.get("content"), str):
            continue
        digest = hashlib.sha256(payload["content"].strip().encode()).hexdigest()
        matches = by_hash.get(digest, [])
        if len(matches) != 1:
            continue
        row = matches[0]
        path = payload.get("file_path")
        if (
            isinstance(path, str)
            and path.strip().lower() not in _MISSING
            and path != row["id"]
        ):
            continue
        payload["file_path"] = row["id"]
        for key in (
            "title",
            "institution",
            "version",
            "published_at",
            "url",
            "review_status",
            "link_status",
        ):
            if not payload.get(key):
                payload[key] = row[key]
        payload["provenance_method"] = "exact_full_document_sha256"
    return result
