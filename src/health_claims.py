"""User-requested source checking limited to installed attributed topic excerpts."""

from __future__ import annotations

import copy
import hashlib
import re
import time
from typing import Any

from evaluation.refusal_detection_v2 import (
    QUESTION_DIAGNOSIS_PATTERNS,
    QUESTION_DOSAGE_PATTERNS,
    SPECIFIC_DOSAGE_PATTERNS,
)
from src.answer_evidence import build_answer_evidence
from src.claim_verification import ClaimReviewer, verify_answer_evidence
from src.knowledge_topics import topic_chunks, topic_selection
from src.medical_core.emergency import get_emergency_response
from src.medical_core.safety import SafetyChecker

NOTICE = (
    "只核对本次提供的专题原文，机器可能误判；不是全网辟谣、医学正确率或个人诊疗意见。"
)


class ExactQuoteReviewer:
    """Locate a model's unchanged quote only when it occurs exactly once."""

    def __init__(self, wrapped: ClaimReviewer) -> None:
        self.wrapped = wrapped

    async def review(self, pairs: list[Any]) -> object:
        raw = await self.wrapped.review(pairs)
        if not isinstance(raw, dict) or not isinstance(raw.get("judgments"), list):
            return raw
        result = copy.deepcopy(raw)
        excerpts = {(p["claim_id"], p["source_id"]): p["excerpt"] for p in pairs}
        for row in result["judgments"]:
            if not isinstance(row, dict):
                continue
            claim_id, source_id = row.get("claim_id"), row.get("source_id")
            if not isinstance(claim_id, str) or not isinstance(source_id, str):
                continue
            excerpt = excerpts.get((claim_id, source_id), "")
            quote = row.get("quote")
            if isinstance(quote, str) and quote.strip() and excerpt.count(quote) == 1:
                row["start"] = excerpt.index(quote)
                row["end"] = row["start"] + len(quote)
        return result


def comparison_chunks(statement: str) -> list[dict[str, Any]]:
    """Group complete excerpts from the same page, reducing repeated model pairs."""
    groups: dict[str, dict[str, Any]] = {}
    for chunk in topic_chunks(statement):
        key = str(chunk["url"])
        if key not in groups:
            value = copy.deepcopy(chunk)
            value["content"] = chunk["section"] + chr(10) + chunk["content"]
            value["file_path"] = (
                "topic/"
                + ("hypertension" if "HTN" in chunk["chunk_id"] else "type2-diabetes")
                + "-excerpts.md"
            )
            groups[key] = value
        else:
            groups[key]["content"] += (
                chr(10) + chunk["section"] + chr(10) + chunk["content"]
            )
            groups[key]["section"] += " / " + chunk["section"]
    for value in groups.values():
        value["content_sha256"] = hashlib.sha256(value["content"].encode()).hexdigest()
    return list(groups.values())


async def check_health_claims(
    statements: list[str], *, reviewer: ClaimReviewer | None = None
) -> dict[str, Any]:
    """Check up to three confirmed statements, preserving input and exact quotes."""
    if not 1 <= len(statements) <= 3 or any(
        not s.strip() or len(s) > 600 for s in statements
    ):
        raise ValueError("Provide 1–3 nonblank statements, at most 600 characters each")
    started = time.perf_counter()
    safety = SafetyChecker().check(chr(10).join(statements))
    if safety.level.value in {"emergency", "blocked"}:
        return {
            "schema_version": "1.0",
            "state": safety.level.value,
            "message": get_emergency_response()
            if safety.level.value == "emergency"
            else safety.rejection_message,
            "items": [],
            "model_calls": 0,
            "notice": NOTICE,
        }
    # Each per-statement bundle uses only the chunks selected for that statement.
    # Combine into one batch without creating a generated medical answer.
    answer = chr(10).join(statements)
    context: list[dict[str, Any]] = []
    selected: list[list[str]] = []
    restricted: list[bool] = []
    seen: set[str] = set()
    for statement in statements:
        limited = SafetyChecker().check(statement).level.value == "restricted" or any(
            re.search(pattern, statement, flags=re.IGNORECASE)
            for pattern in (
                *QUESTION_DIAGNOSIS_PATTERNS,
                *QUESTION_DOSAGE_PATTERNS,
                *SPECIFIC_DOSAGE_PATTERNS,
                r"(?:我|本人|我家|爸爸|妈妈|奶奶|爷爷|孩子|患者本人).{0,12}(?:得了|患有|确诊|停药|换药|加药|减药)",
            )
        )
        restricted.append(limited)
        chunks = [] if limited else comparison_chunks(statement)
        selected.append([c["file_path"] for c in chunks])
        for chunk in chunks:
            if chunk["file_path"] not in seen:
                context.append(
                    {
                        "kind": "lightrag_chunk",
                        "id": chunk["chunk_id"],
                        "payload": chunk,
                    }
                )
                seen.add(chunk["file_path"])
    bundle = build_answer_evidence(answer=answer, fused_context={"evidence": context})
    # Treat user-confirmed input as claims, never as an AI response/citation.
    bundle["claims"] = []
    offset = 0
    for i, statement in enumerate(statements):
        bundle["claims"].append(
            {
                "id": f"C{i + 1}",
                "text": statement,
                "start": offset,
                "end": offset + len(statement),
                "evidence_links": [
                    {
                        "source_id": source["id"],
                        "basis": "explicit_source_tag",
                        "citation": "user_requested_topic_comparison",
                        "verification": {
                            "status": "unverified",
                            "method": "none",
                            "rationale": "待核对",
                        },
                    }
                    for source in bundle["sources"]
                    if source["source_file"] in selected[i]
                ],
                "unresolved_citations": [],
                "verification": {
                    "status": "unverified",
                    "method": "none",
                    "rationale": "待核对",
                },
                "applicability": {
                    "status": "not_assessed",
                    "limitations": ["未评估个人适用性"],
                },
            }
        )
        offset += len(statement) + 1
    bundle["status"] = "ready"
    bundle["extraction"]["candidate_count"] = len(statements)
    bundle["extraction"]["returned_count"] = len(statements)
    bundle = await verify_answer_evidence(
        bundle,
        answer=answer,
        reviewer=ExactQuoteReviewer(reviewer) if reviewer else None,
        timeout_seconds=25.0,
    )
    sources = {s["id"]: s for s in bundle["sources"]}
    items = []
    for i, claim in enumerate(bundle["claims"]):
        links = claim["evidence_links"]
        items.append(
            {
                "id": claim["id"],
                "statement": statements[i],
                "coverage_notes": topic_selection(statements[i])[1],
                "next_step": "请把原问题、症状或用药情况带给医生或药师确认；不要据此自行诊断或调整用药。"
                if restricted[i]
                else "请查看逐项原文与理由，保留原句的对象和条件；需要个人诊疗判断时向医生或药师确认。"
                if links
                else "请明确疾病类型或换一个本专题覆盖的问题；没有资料不表示该说法正确或错误。",
                "status": "outside_scope"
                if restricted[i]
                else claim["verification"]["status"]
                if links
                else "no_material",
                "reason": "涉及个人诊断或用药，请向医生或药师确认，本入口不作个人结论。"
                if restricted[i]
                else claim["verification"]["rationale"]
                if links
                else "当前两个专题没有匹配资料，无法核实；不表示这句话正确或错误。",
                "comparisons": [
                    {
                        "source": sources[link["source_id"]],
                        "verification": link["verification"],
                    }
                    for link in links
                ],
            }
        )
    run = bundle.get("verification_run")
    return {
        "schema_version": "1.0",
        "state": "ready",
        "items": items,
        "notice": NOTICE,
        "model_calls": run["model_calls"] if run is not None else 0,
        "verification_run": run,
        "quote_position_method": "unique_exact_quote_lookup_then_strict_validation",
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
        "scope": "高血压和2型糖尿病基础专题；最多3条说法、6个专题原文比较。未评估个人适用性。",
    }
