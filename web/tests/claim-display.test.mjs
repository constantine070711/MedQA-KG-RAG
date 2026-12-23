import assert from "node:assert/strict";
import test from "node:test";
import {
  validClaims,
  validVerification,
  claimCoverage,
  claimStatus,
  sourceLink,
} from "../src/lib/claim-display.ts";

const source = {
  id: "S1",
  text_kind: "document_excerpt",
  excerpt: "🧪合成原文。",
};
const verify = {
  status: "supported",
  method: "llm_source_entailment_v1",
  rationale: "合成理由",
  quote: { source_id: "S1", text: "🧪合成原文。", start: 0, end: 6 },
};
const claim = {
  id: "C1",
  text: "🧪候选结论。",
  start: 0,
  end: 6,
  evidence_links: [{ source_id: "S1", verification: verify }],
  unresolved_citations: [],
};
const response = {
  answer: claim.text,
  answer_evidence: {
    schema_version: "1.0",
    status: "ready",
    claims: [claim],
    sources: [source],
  },
};

test("Unicode claims must match the actual answer before display", () => {
  assert.equal(validClaims(response).length, 1);
  assert.equal(validClaims({ ...response, answer: "其他回答" }).length, 0);
  assert.equal(
    validClaims({
      ...response,
      answer_evidence: {
        ...response.answer_evidence,
        schema_version: "future",
      },
    }).length,
    0,
  );
});
test("quote integrity is required before showing a machine label", () => {
  assert.equal(validVerification(verify, source), "supported");
  for (const changed of [
    { ...verify, quote: { ...verify.quote, text: "编造" } },
    { ...verify, method: "none" },
    { ...verify, quote: { ...verify.quote, end: 99 } },
  ])
    assert.equal(validVerification(changed, source), "unverified");
  assert.equal(
    validVerification(verify, { ...source, text_kind: "structured_record" }),
    "unverified",
  );
  assert.equal(
    validVerification(verify, { ...source, excerpt_truncated: true }),
    "unverified",
  );
});
test("coverage is derived from actual records rather than backend count claims", () => {
  assert.deepEqual(claimCoverage(response), {
    counts: { supported: 1, contradicted: 0, insufficient: 0, unverified: 0 },
    total: 1,
    pairs: 1,
    checked: 1,
  });
  assert.equal(
    claimCoverage({
      ...response,
      answer_evidence: {
        ...response.answer_evidence,
        verification_run: { checked_pairs: 99 },
      },
    }).checked,
    1,
  );
});
test("missing links and unresolved citations block supported aggregation", () => {
  assert.equal(
    claimStatus({ ...claim, unresolved_citations: ["[9]"] }, [source]),
    "unverified",
  );
  assert.equal(
    claimStatus({ ...claim, evidence_links: [] }, [source]),
    "unverified",
  );
});
test("conflicting evidence is retained when another source supports", () => {
  assert.equal(
    claimStatus(
      {
        ...claim,
        evidence_links: [
          ...claim.evidence_links,
          {
            source_id: "S1",
            verification: { ...verify, status: "contradicted" },
          },
        ],
      },
      [source],
    ),
    "contradicted",
  );
});
test("source links allow only external HTTP URLs without credentials", () => {
  for (const value of [
    "javascript:alert(1)",
    "file:///private",
    "https://user:pass@example.org",
    "bad",
    null,
  ])
    assert.equal(sourceLink(value), null);
  assert.equal(
    sourceLink("https://example.org/source"),
    "https://example.org/source",
  );
});
