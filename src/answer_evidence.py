"""Versioned candidate-claim provenance, without semantic or medical verification.

Only the final visible answer and this turn's returned evidence are accepted.
An explicit citation can select file candidates; it never establishes entailment.
This module uses only the standard library, including on the emergency path.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Literal, NotRequired, TypedDict

VerificationStatus = Literal["unverified", "supported", "contradicted", "insufficient"]


class Verification(TypedDict):
    status: VerificationStatus
    method: str
    rationale: str
    quote: NotRequired[VerificationQuote]


class VerificationQuote(TypedDict):
    source_id: str
    text: str
    start: int
    end: int


class Applicability(TypedDict):
    status: Literal["not_assessed"]
    limitations: list[str]


class SourceLocation(TypedDict):
    chunk_id: str | None
    page: str | int | None
    section: str | None
    start: int | None
    end: int | None
    offset_basis: Literal["returned_chunk"] | None


class SourceMetadata(TypedDict):
    title: str | None
    institution: str | None
    version: str | None
    published_at: str | None
    url: str | None
    review_status: NotRequired[str | None]
    link_status: NotRequired[str | None]
    provenance_method: NotRequired[str | None]
    usage_conditions: NotRequired[str | None]
    jurisdiction: NotRequired[str | None]
    license_status: NotRequired[str | None]
    accessed_at: NotRequired[str | None]


class EvidenceSource(TypedDict):
    id: str
    evidence_id: str | None
    kind: str
    text_kind: Literal["document_excerpt", "structured_record"]
    excerpt: str | None
    excerpt_truncated: bool
    source_file: str | None
    citation_aliases: NotRequired[list[str]]
    provenance: list[str]
    location: SourceLocation
    metadata: SourceMetadata


class EvidenceLink(TypedDict):
    source_id: str
    basis: Literal["explicit_citation_file", "explicit_source_tag"]
    citation: str
    verification: Verification


class CandidateClaim(TypedDict):
    id: str
    text: str
    start: int
    end: int
    evidence_links: list[EvidenceLink]
    unresolved_citations: list[str]
    verification: Verification
    applicability: Applicability


class ExtractionSummary(TypedDict):
    method: Literal["sentence_candidates_v1"]
    candidate_count: int
    returned_count: int
    truncated: bool
    source_count: int
    sources_truncated: bool


class AnswerEvidence(TypedDict):
    schema_version: Literal["1.0"]
    status: Literal["ready", "empty", "not_applicable"]
    offset_unit: Literal["unicode_code_point"]
    answer_sha256: str
    retrieval_state: Literal["available", "empty", "missing", "error", "not_run"]
    claims: list[CandidateClaim]
    sources: list[EvidenceSource]
    extraction: ExtractionSummary
    limitations: list[str]
    verification_run: NotRequired[VerificationRun]


class VerificationRun(TypedDict):
    state: Literal["disabled", "skipped", "completed", "partial", "error"]
    method: str
    model: str | None
    total_pairs: int
    eligible_pairs: int
    attempted_pairs: int
    checked_pairs: int
    invalid_or_missing_pairs: int
    model_calls: int
    counts: dict[str, int]
    limitations: list[str]


_MAX_CLAIMS = 24
_MAX_SOURCES = 100
_MAX_EXCERPT = 1200
_CITATION = re.compile(r"\[(?P<number>\d+)\]|\[来源\s*[：:]\s*(?P<file>[^]\n]+)\]")
_BOUNDARY = re.compile(
    r"(?:[。！？!?]+|\.(?!\d)(?=\s|\[|$))(?:[ \t]*\[(?:\d+|来源\s*[：:][^]\n]+)\])*"
)
_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*#*\s*$")
_PREFIX = re.compile(r"^\s*(?:>\s*)?(?:(?:[-*+] |\d+[.)、][ \t]+))?")
_REFERENCE_HEADING = re.compile(
    r"^(?:references|参考(?:资料|文献)?|引用(?:来源|资料|文献)?)\s*[:：]?\s*$",
    re.IGNORECASE,
)
_DISCLAIMER_HEADING = re.compile(r"^(?:⚠️?\s*)?(?:\*\*)?医疗免责声明(?:\*\*)?[:：]?$")
_STRUCTURED_KINDS = {
    "neo4j_node",
    "neo4j_triple",
    "lightrag_entity",
    "lightrag_relation",
}


def _text(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    cleaned = value.strip()
    return None if cleaned.lower() in {"unknown", "none", "null", "n/a"} else cleaned


def _unverified() -> Verification:
    return {
        "status": "unverified",
        "method": "none",
        "rationale": "尚未核验原文是否支持这条候选结论，引用或路径关联不代表结论成立。",
    }


def _candidate_spans(answer: str) -> tuple[list[tuple[int, int]], bool]:
    """Keep verbatim sentence candidates, skipping recognized non-prose blocks."""
    spans: list[tuple[int, int]] = []
    offset = 0
    reference_level: int | None = None
    fence: str | None = None
    skipped = False
    for line in answer.splitlines(keepends=True):
        stripped = line.strip()
        heading = _HEADING.match(line.rstrip("\r\n"))
        if fence is None and _DISCLAIMER_HEADING.fullmatch(stripped):
            break
        if stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            if fence is None:
                fence = marker
            elif marker == fence:
                fence = None
            skipped = True
        elif fence is not None:
            skipped = True
        elif heading:
            level = len(heading[1])
            if reference_level is not None and level <= reference_level:
                reference_level = None
            if _REFERENCE_HEADING.fullmatch(heading[2]):
                reference_level = level
        elif _REFERENCE_HEADING.fullmatch(stripped):
            reference_level = 7
        elif reference_level is not None:
            pass
        elif stripped.startswith("|") or re.fullmatch(r"[-*_]{3,}", stripped):
            skipped = True
        elif stripped:
            prefix = _PREFIX.match(line)
            start = prefix.end() if prefix else 0
            if _CITATION.sub("", line[start:]).strip():
                end = len(line.rstrip())
                cursor = start
                for match in _BOUNDARY.finditer(line, start, end):
                    stop = match.end()
                    left = (
                        cursor
                        + len(line[cursor:stop])
                        - len(line[cursor:stop].lstrip())
                    )
                    if left < stop:
                        spans.append((offset + left, offset + stop))
                    cursor = stop
                left = cursor + len(line[cursor:end]) - len(line[cursor:end].lstrip())
                if left < end:
                    spans.append((offset + left, offset + end))
            elif spans:
                # A citation-only next line explicitly annotates the adjacent
                # sentence/quote. Preserve its literal span; no semantic support
                # is inferred, and headings/blank paragraphs break adjacency.
                gap = answer[spans[-1][1]:offset + start]
                if not gap.strip(" \t\r\n>") and gap.count("\n") <= 1:
                    spans[-1] = (spans[-1][0], offset + len(line.rstrip()))
        offset += len(line)
    return spans, skipped


def _clinical_aliases(payload: dict[str, Any]) -> list[str]:
    if payload.get("provenance_method") != "current_curated_relation_section":
        return []
    from src.graph_sources import clinical_citation_aliases

    return clinical_citation_aliases(payload)


def _sources(context: dict[str, Any]) -> tuple[list[EvidenceSource], int]:
    sources: list[EvidenceSource] = []
    evidence = context.get("evidence")
    if not isinstance(evidence, list):
        return sources, 0
    for item in evidence:
        if not isinstance(item, dict):
            continue
        kind = _text(item.get("kind"))
        payload = item.get("payload")
        payload = payload if isinstance(payload, dict) else {}
        content = payload.get("content")
        is_document = kind == "lightrag_chunk"
        if is_document and (not isinstance(content, str) or not content.strip()):
            continue
        if not is_document and kind not in _STRUCTURED_KINDS:
            continue
        excerpt = (
            content[:_MAX_EXCERPT] if is_document and isinstance(content, str) else None
        )
        page = payload.get("page")
        if isinstance(page, bool) or not isinstance(page, (str, int)):
            page = None
        provenance = item.get("sources")
        sources.append(
            {
                "id": f"S{len(sources) + 1}",
                "evidence_id": _text(item.get("id")),
                "kind": kind or "",
                "text_kind": "document_excerpt" if is_document else "structured_record",
                "excerpt": excerpt,
                "excerpt_truncated": excerpt is not None
                and isinstance(content, str)
                and len(content) > _MAX_EXCERPT,
                "source_file": _text(payload.get("file_path")),
                "citation_aliases": _clinical_aliases(payload),
                "provenance": [p for p in provenance if isinstance(p, str)]
                if isinstance(provenance, list)
                else [],
                "location": {
                    "chunk_id": _text(payload.get("chunk_id"))
                    or (_text(payload.get("id")) if is_document else None),
                    "page": page,
                    "section": _text(payload.get("section")),
                    "start": 0 if excerpt is not None else None,
                    "end": len(excerpt) if excerpt is not None else None,
                    "offset_basis": "returned_chunk" if excerpt is not None else None,
                },
                "metadata": {
                    "title": _text(payload.get("title")),
                    "institution": _text(payload.get("institution")),
                    "version": _text(payload.get("version")),
                    "published_at": _text(payload.get("published_at")),
                    "url": _text(payload.get("url")),
                    "review_status": _text(payload.get("review_status")),
                    "link_status": _text(payload.get("link_status")),
                    "provenance_method": _text(payload.get("provenance_method")),
                    "usage_conditions": _text(payload.get("usage_conditions")),
                    "jurisdiction": _text(payload.get("jurisdiction")),
                    "license_status": _text(payload.get("license_status")),
                    "accessed_at": _text(payload.get("accessed_at")),
                },
            }
        )
    return sources[:_MAX_SOURCES], len(sources)


def _links(
    text: str, sources: list[EvidenceSource], citations: dict[str, Any]
) -> tuple[list[EvidenceLink], list[str]]:
    references = citations.get("reference_items")
    references = (
        references
        if isinstance(references, list) and not citations.get("error")
        else []
    )
    links: list[EvidenceLink] = []
    unresolved: list[str] = []
    seen: set[tuple[str, str]] = set()
    for marker in _CITATION.finditer(text):
        path = _text(marker["file"])
        basis: Literal["explicit_citation_file", "explicit_source_tag"] = (
            "explicit_source_tag"
        )
        if marker["number"] is not None:
            basis = "explicit_citation_file"
            matches = [
                ref
                for ref in references
                if isinstance(ref, dict)
                and type(ref.get("index")) is int
                and str(ref["index"]) == marker["number"]
            ]
            # Duplicate numbers are ambiguous, including duplicates pointing to one file.
            path = _text(matches[0].get("source_file")) if len(matches) == 1 else None
        candidates = [
            source
            for source in sources
            if path is not None and source["source_file"] == path
        ]
        if not candidates and path is not None:
            # Legacy labels resolve only through an explicit current-graph binding.
            aliases = [source for source in sources if path in source.get("citation_aliases", [])]
            if len({source["source_file"] for source in aliases}) == 1:
                candidates = aliases
        if not candidates and marker[0] not in unresolved:
            unresolved.append(marker[0])
        for source in candidates:
            key = (source["id"], marker[0])
            if key not in seen:
                seen.add(key)
                links.append(
                    {
                        "source_id": source["id"],
                        "basis": basis,
                        "citation": marker[0],
                        "verification": _unverified(),
                    }
                )
    return links, unresolved


def build_answer_evidence(
    *,
    answer: str,
    fused_context: dict[str, Any] | None = None,
    citations: dict[str, Any] | None = None,
    safety_level: str | None = None,
    decision: dict[str, Any] | None = None,
) -> AnswerEvidence:
    """Build request-local candidate claims; never output a verified medical claim.

    Offsets are half-open Python Unicode code points in the final visible answer
    or returned chunk, not PDF coordinates or JavaScript UTF-16 offsets. IDs are
    local to this envelope; answer_sha256 binds them to this answer's exact text.
    """
    gate = decision or {}
    context = fused_context or {}
    not_applicable = (
        safety_level in {"blocked", "emergency"}
        or gate.get("decision") == "refuse"
        or gate.get("is_final_refusal")
        or gate.get("reason_code")
        in {
            "SAFETY_BLOCKED",
            "EMERGENCY_ESCALATION",
            "UNSAFE_ANSWER_REPLACEMENT",
            "UNSAFE_ANSWER",
        }
    )
    result: AnswerEvidence = {
        "schema_version": "1.0",
        "status": "not_applicable" if not_applicable else "empty",
        "offset_unit": "unicode_code_point",
        "answer_sha256": hashlib.sha256(answer.encode("utf-8")).hexdigest(),
        "retrieval_state": "missing",
        "claims": [],
        "sources": [],
        "extraction": {
            "method": "sentence_candidates_v1",
            "candidate_count": 0,
            "returned_count": 0,
            "truncated": False,
            "source_count": 0,
            "sources_truncated": False,
        },
        "limitations": [
            "candidate_sentences_not_semantic_key_claims",
            "claim_support_not_checked",
            "personal_applicability_not_assessed",
        ],
    }
    if safety_level in {"blocked", "emergency"} or gate.get("reason_code") in {
        "SAFETY_BLOCKED",
        "EMERGENCY_ESCALATION",
    }:
        result["retrieval_state"] = "not_run"
        return result
    if context.get("error") or context.get("status") in {"error", "failure"}:
        result["retrieval_state"] = "error"
    elif isinstance(context.get("evidence"), list):
        result["sources"], count = _sources(context)
        result["extraction"]["source_count"] = count
        result["extraction"]["sources_truncated"] = count > len(result["sources"])
        result["retrieval_state"] = "available" if result["sources"] else "empty"
    if not_applicable:
        result["sources"] = []
        return result
    spans, skipped = _candidate_spans(answer)
    result["extraction"]["candidate_count"] = len(spans)
    result["extraction"]["truncated"] = len(spans) > _MAX_CLAIMS
    if skipped:
        result["limitations"].append("unsupported_blocks_skipped")
    for start, end in spans[:_MAX_CLAIMS]:
        links, unresolved = _links(
            answer[start:end], result["sources"], citations or {}
        )
        result["claims"].append(
            {
                "id": f"C{len(result['claims']) + 1}",
                "text": answer[start:end],
                "start": start,
                "end": end,
                "evidence_links": links,
                "unresolved_citations": unresolved,
                "verification": _unverified(),
                "applicability": {
                    "status": "not_assessed",
                    "limitations": ["尚未判断这条内容是否适用于个人。"],
                },
            }
        )
    result["extraction"]["returned_count"] = len(result["claims"])
    if result["claims"]:
        result["status"] = "ready"
    return result
