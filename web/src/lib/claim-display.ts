import type {
  AgentResponse,
  AnswerEvidenceSource,
  CandidateClaim,
  ClaimVerification,
  ClaimVerificationStatus,
} from "./types.ts";

export const CLAIM_LABELS: Record<ClaimVerificationStatus, string> = {
  supported: "机器判断原文支持",
  contradicted: "机器提示存在冲突",
  insufficient: "当前原文不足以支持",
  unverified: "尚未核验",
};

export function validClaims(response: AgentResponse): CandidateClaim[] {
  const data = response.answer_evidence;
  if (
    data?.schema_version !== "1.0" ||
    data.status !== "ready" ||
    !Array.isArray(data.claims)
  )
    return [];
  const text = Array.from(response.answer ?? "");
  return data.claims.filter(
    (c) =>
      c &&
      Number.isInteger(c.start) &&
      Number.isInteger(c.end) &&
      c.start >= 0 &&
      c.end > c.start &&
      c.end <= text.length &&
      text.slice(c.start, c.end).join("") === c.text,
  );
}

export function validVerification(
  value: ClaimVerification | undefined,
  source?: AnswerEvidenceSource,
): ClaimVerificationStatus {
  if (
    !value ||
    value.method !== "llm_source_entailment_v1" ||
    !["supported", "contradicted", "insufficient"].includes(value.status)
  )
    return "unverified";
  const quote = value.quote;
  if (
    !source ||
    source.text_kind !== "document_excerpt" ||
    source.excerpt_truncated ||
    !quote ||
    quote.source_id !== source.id ||
    !quote.text?.trim() ||
    !Number.isInteger(quote.start) ||
    !Number.isInteger(quote.end) ||
    quote.start < 0 ||
    quote.end <= quote.start ||
    quote.end > Array.from(source.excerpt ?? "").length ||
    Array.from(source.excerpt ?? "")
      .slice(quote.start, quote.end)
      .join("") !== quote.text ||
    !value.rationale?.trim()
  )
    return "unverified";
  return value.status;
}

export function claimStatus(
  claim: CandidateClaim,
  sources: AnswerEvidenceSource[],
): ClaimVerificationStatus {
  const links = Array.isArray(claim.evidence_links) ? claim.evidence_links : [];
  const statuses = links.map((link) =>
    validVerification(
      link.verification,
      sources.find((s) => s.id === link.source_id),
    ),
  );
  if (statuses.includes("contradicted")) return "contradicted";
  if (
    !statuses.length ||
    statuses.includes("unverified") ||
    claim.unresolved_citations?.length
  )
    return "unverified";
  return statuses.includes("supported") ? "supported" : "insufficient";
}

export function claimCoverage(response: AgentResponse) {
  const claims = validClaims(response);
  const sources = response.answer_evidence?.sources ?? [];
  const counts: Record<ClaimVerificationStatus, number> = {
    supported: 0,
    contradicted: 0,
    insufficient: 0,
    unverified: 0,
  };
  const pairs = new Map<string, ClaimVerificationStatus>();
  for (const claim of claims) {
    counts[claimStatus(claim, sources)] += 1;
    for (const link of claim.evidence_links ?? [])
      pairs.set(
        claim.id + "/" + link.source_id,
        validVerification(
          link.verification,
          sources.find((s) => s.id === link.source_id),
        ),
      );
  }
  return {
    counts,
    total: claims.length,
    pairs: pairs.size,
    checked: [...pairs.values()].filter((status) => status !== "unverified")
      .length,
  };
}

export function sourceLink(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const value = new URL(url);
    if (
      !["http:", "https:"].includes(value.protocol) ||
      value.username ||
      value.password
    )
      return null;
    return value.href;
  } catch {
    return null;
  }
}
