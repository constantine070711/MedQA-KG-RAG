"""Bind legacy clinical graph citations to current, exact curated sections."""

from __future__ import annotations

import copy
import hashlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.relation_rebuild import parse_curated_relations
from src.source_catalog import scan_sources

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def _clinical_sections() -> dict[tuple[str, str, str, str], dict[str, Any]]:
    """Require the current curated relation and its complete section to agree."""
    catalog = {row["id"]: row for row in scan_sources()}
    by_name: dict[str, list[str]] = {}
    for path in catalog:
        by_name.setdefault(Path(path).name, []).append(path)
    relations = parse_curated_relations(
        ROOT / "data/raw", ROOT / "data/entities/entities.json"
    )
    sections = {}
    for relation in relations["relations"]:
        name, _, heading = relation["source"].partition("#")
        candidates = by_name.get(name, [])
        if len(candidates) != 1 or not heading:
            continue
        path = candidates[0]
        document = (ROOT / path).read_text(encoding="utf-8")
        matches = list(
            re.finditer(r"^##[ \t]+([^\r\n]+)[ \t]*\r?$", document, re.MULTILINE)
        )
        selected = [
            (match, matches[i + 1].start() if i + 1 < len(matches) else len(document))
            for i, match in enumerate(matches)
            if match[1].strip() == heading
        ]
        if len(selected) != 1:
            continue
        match, end = selected[0]
        content = document[match.end() : end].strip()
        if not content:
            continue
        key = (
            relation["subject"],
            relation["rel_type"],
            relation["object"],
            relation["source"],
        )
        sections[key] = {
            "chunk_id": "clinical-section-"
            + hashlib.sha256((path + "#" + heading).encode()).hexdigest()[:20],
            "file_path": path + "#" + heading,
            "domain": "medical",
            "citation_aliases": [relation["source"]],
            "section": heading,
            "content": content,
            "document_sha256": hashlib.sha256(document.encode()).hexdigest(),
            "content_sha256": hashlib.sha256(content.encode()).hexdigest(),
            "title": catalog[path]["title"],
            "institution": catalog[path]["institution"],
            "published_at": catalog[path]["published_at"],
            "version": catalog[path]["version"],
            "url": catalog[path]["url"],
            "review_status": catalog[path]["review_status"],
            "provenance_method": "current_curated_relation_section",
            "scope": catalog[path]["applicability"],
        }
    return sections


def bind_clinical_sources(
    graph: dict[str, Any], *, max_chars: int = 3500, max_chunks: int = 6
) -> dict[str, Any]:
    """Attach only source excerpts that fit whole in the model and evidence budgets."""
    result = copy.deepcopy(graph)
    by_key = _clinical_sections()
    chunks: dict[str, dict[str, Any]] = {}
    used = 0
    for edge in result.get("edges", []):
        properties = edge.get("properties") or {}
        key = (
            edge.get("source"),
            edge.get("relation_type"),
            edge.get("target"),
            properties.get("source"),
        )
        if not all(isinstance(part, str) for part in key):
            continue
        chunk = by_key.get((str(key[0]), str(key[1]), str(key[2]), str(key[3])))
        if chunk is None:
            continue
        path = chunk["file_path"]
        if path not in chunks:
            cost = len(chunk["content"]) + len(path) + 120
            if used + cost > max_chars or len(chunks) >= max_chunks:
                continue
            used += cost
            chunks[path] = copy.deepcopy(chunk)
        properties.update(
            {
                "source_file": path,
                "section": chunk["section"],
                "document_sha256": chunk["document_sha256"],
                "provenance_method": chunk["provenance_method"],
            }
        )
        edge["properties"] = properties
    result["source_chunks"] = list(chunks.values())
    return result


def clinical_source_prompt(chunks: list[dict[str, Any]]) -> str:
    """Render the exact sections selected before generation."""
    if not chunks:
        return ""
    lines = [
        "图谱关系对应的本地整理原文（未完成医学专业复核）。引用使用所列完整来源标签。"
    ]
    for chunk in chunks:
        lines.extend(
            [
                f"[来源: {chunk['file_path']}] {chunk['title']} / {chunk['section']}",
                chunk["content"],
            ]
        )
    return "\n".join(lines)


def clinical_citation_aliases(payload: dict[str, Any]) -> list[str]:
    """Accept aliases only if the returned excerpt matches the installed section."""
    if payload.get("provenance_method") != "current_curated_relation_section":
        return []
    for chunk in _clinical_sections().values():
        if (
            payload.get("file_path") == chunk["file_path"]
            and payload.get("content") == chunk["content"]
            and payload.get("document_sha256") == chunk["document_sha256"]
        ):
            return list(chunk["citation_aliases"])
    return []
