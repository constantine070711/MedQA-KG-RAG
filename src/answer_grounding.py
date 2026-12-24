"""Request-local citation checks and bounded source explanations.

This guard does not infer semantic support. It can reject an unresolvable
citation, or present curated explanations for scope-sensitive label topics.
"""
from __future__ import annotations

import json
import re
from typing import Any

_TAG = re.compile(r"\[来源\s*[:：]\s*([^]\n]+)\]")


def split_mixed_answer(answer: str) -> tuple[str, str, dict[str, Any]]:
    """Accept explicit model sections; never guess a safe general paragraph."""
    from src.question_domain import has_medical_cue

    raw = answer.strip()
    fence = chr(96) * 3
    if raw.startswith(fence):
        raw = raw.split(chr(10), 1)[-1].rsplit(fence, 1)[0].strip()
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        return answer, "", {"mixed_sections": "not_structured"}
    if not isinstance(value, dict) or set(value) != {"health_answer", "general_answer"} or not all(isinstance(v, str) for v in value.values()):
        return "", "", {"mixed_sections": "invalid_structure"}
    general = value["general_answer"].strip()
    # This is a conservative lexical boundary, not a semantic safety proof.
    health_terms = "营养|饮食|食品|食物|喝水|饮水|睡前|睡眠|运动|锻炼|减重|补钙|钠|蛋白质|全谷|蔬菜|水果|牛奶|奶类|虾皮|芝麻酱|多吃|少吃|冷藏|冷冻|剩菜|加热|复热|过期|保质期|摄入|处方|毫克|毫升|剂量|服用|健康|病|药|医院|医生|diet|dose|health|medical|symptom|treat|food|nutrition|calorie"
    fragments = re.split(r"(?<=[。！？!?；;])|[\n]+", general)
    clean = [part for part in fragments if part.strip() and not (
        _TAG.search(part) or has_medical_cue(part)
        or re.search(health_terms, part, re.IGNORECASE)
        or re.search(r"https?://|\[[^]]*来源", part))]
    removed = len(clean) != len([p for p in fragments if p.strip()])
    general = "".join(clean).strip()
    # A fragment after a removed health sentence needs its own concrete
    # technical cue. Do not preserve dangling instructions such as '每天两次'.
    if removed and not re.search(r"Excel|表格|筛选|时钟|闹钟|截图|按键|电源键|音量键|设置|应用|软件|代码|Python|文件|路由器|WiFi|菜单|按钮", general, re.IGNORECASE):
        general = ""
    return value["health_answer"], general, {
        "mixed_sections": ("general_filtered" if general else "general_withheld") if removed else "structured",
        "general_fragments_removed": len([p for p in fragments if p.strip()]) - len(clean),
        "general_semantic_support_checked": False,
    }


def constrain_answer(answer: str, chunks: list[dict[str, Any]], *,
                     domain: str, strict: bool = False) -> tuple[str, dict[str, Any]]:
    """Keep citation bindings exact; fall back to supplied curated explanations."""
    general = ""
    mixed_report: dict[str, Any] = {}
    if domain == "mixed":
        answer, general, mixed_report = split_mixed_answer(answer)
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
        **mixed_report,
    }
    if domain == "general" or (not invalid and not strict and answer.strip()):
        return _join_parts(answer, general, domain), report
    official = [c for c in chunks if c.get("provenance_method") == "attributed_official_excerpt"
                and c.get("explanation") and c.get("file_path")]
    report["action"] = "curated_explanations" if official else "evidence_gap"
    if not official:
        return _join_parts("本轮健康资料不足或出处无法与已返回原文对应，目前不能据此给出可靠说明。", general, domain), report
    if domain == "mixed":
        lead = "以下健康部分采用可回查资料的项目说明："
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
    return _join_parts("\n\n".join(lines), general, domain), report


def _join_parts(health: str, general: str, domain: str) -> str:
    if domain != "mixed":
        return health
    if not general:
        return health
    return "健康资料：" + chr(10) + health + chr(10) * 2 + "日常辅助（一般知识）：" + chr(10) + general
