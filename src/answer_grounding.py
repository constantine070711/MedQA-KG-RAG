"""Request-local citation checks and bounded source explanations.

This guard does not infer semantic support. It can reject an unresolvable
citation, or present curated explanations for scope-sensitive label topics.
"""
from __future__ import annotations

import re
from typing import Any

_TAG = re.compile(r"\[来源\s*[:：]\s*([^]\n]+)\]")


def constrain_answer(answer: str, chunks: list[dict[str, Any]], *,
                     domain: str, strict: bool = False) -> tuple[str, dict[str, Any]]:
    """Keep citation bindings exact; fall back to supplied curated explanations."""
    allowed = {c.get("file_path") for c in chunks if c.get("file_path")}
    aliases = {alias for c in chunks for alias in c.get("citation_aliases", [])}
    from src.graph_sources import clinical_citation_aliases
    for chunk in chunks:
        if chunk.get("provenance_method") == "current_curated_relation_section":
            aliases.update(clinical_citation_aliases(chunk))
    invalid = sorted({m[1].strip() for m in _TAG.finditer(answer) if m[1].strip() not in allowed | aliases})
    report: dict[str, Any] = {
        "method": "exact_returned_citations_and_curated_scope",
        "unresolved_source_tags": invalid,
        "semantic_support_checked": False,
        "action": "unchanged",
    }
    if domain == "general" or (not invalid and not strict):
        return answer, report
    official = [c for c in chunks if c.get("provenance_method") == "attributed_official_excerpt"
                and c.get("explanation") and c.get("file_path")]
    report["action"] = "curated_explanations" if official else "evidence_gap"
    if not official:
        return "本轮回答的出处无法与已返回原文对应，目前不能据此给出可靠说明。请缩小问题范围后重试。", report
    if domain == "mixed":
        # Do not mix an ungrounded free-form health answer into general advice.
        # The user can ask the general part separately instead of silently losing it.
        lead = "本轮先列出可回查的健康资料说明；日常问题部分请单独提问。"
    else:
        lead = "以下是本轮可回查资料的项目说明："
    lines = [lead]
    seen: set[str] = set()
    for chunk in official[:6]:
        if chunk["file_path"] in seen:
            continue
        seen.add(chunk["file_path"])
        lines.append("- " + chunk["explanation"] + " [来源: " + chunk["file_path"] + "]")
    scopes = list(dict.fromkeys(c["scope"] for c in official[:6] if c.get("scope")))
    if scopes:
        lines.append("资料范围：" + "；".join(scopes))
    return "\n\n".join(lines), report
