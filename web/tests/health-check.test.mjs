import assert from "node:assert/strict";
import test from "node:test";
import {
  splitStatements,
  checkedHealthResult,
} from "../src/lib/health-check.ts";

test("splitting preserves negation conditions and all original non-whitespace text", () => {
  const text =
    "高血压通常没有症状。风险增加不表示一定发生；\n2型糖尿病可能多年没发现。";
  const parts = splitStatements(text);
  assert.deepEqual(parts, [
    "高血压通常没有症状。",
    "风险增加不表示一定发生；",
    "2型糖尿病可能多年没发现。",
  ]);
  assert.equal(parts.join(""), text.replace(/\s/g, ""));
});
test("splitting never silently truncates excess statements or invents assertions", () => {
  assert.equal(splitStatements("一。二。三。四。").length, 4);
  assert.deepEqual(splitStatements("  \n "), []);
  assert.deepEqual(splitStatements("值为1.5，是否有依据？"), [
    "值为1.5，是否有依据？",
  ]);
});

test("supported labels require exact quote integrity and conflicts override support", () => {
  const source = {
    id: "S1",
    text_kind: "document_excerpt",
    excerpt: "abc😀def",
    excerpt_truncated: false,
  };
  const verification = {
    status: "supported",
    method: "llm_source_entailment_v1",
    rationale: "test",
    quote: { source_id: "S1", text: "😀", start: 3, end: 4 },
  };
  const base = {
    items: [{ status: "supported", comparisons: [{ source, verification }] }],
  };
  assert.equal(checkedHealthResult(base).items[0].status, "supported");
  const invalid = structuredClone(base);
  invalid.items[0].comparisons[0].verification.quote.text = "invented";
  assert.equal(checkedHealthResult(invalid).items[0].status, "unverified");
  const conflict = structuredClone(base);
  conflict.items[0].comparisons.push({
    source,
    verification: { ...verification, status: "contradicted" },
  });
  assert.equal(checkedHealthResult(conflict).items[0].status, "contradicted");
  assert.equal(base.items[0].comparisons.length, 1);
});
