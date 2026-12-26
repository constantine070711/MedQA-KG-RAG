import assert from "node:assert/strict";
import test from "node:test";
import { answerGuidance, evidenceSummary, citationSummary } from "../src/lib/answer-trust.ts";

const document = {kind: "lightrag_chunk", payload: {content: "合成原文"}};
const graph = {kind: "neo4j_triple", payload: {source: "甲", target: "乙", relation_type: "RELATED_TO"}};
const normal = {
  safety_level: "safe", answer: "合成回答",
  reliability_decision: {decision: "allow", reason_code: "RELIABLE_ANSWER", confidence: 0.9},
  fused_context: {status: "ok", evidence: [document, graph]},
  citations: {reference_items: [{entity_name: "合成条目"}], grounded_ratio: 1},
};

test("general answers skip medical reference labels and evidence", () => {
  const response = {domain: "general", safety_level: "caution",
    reliability_decision: {decision: "allow", reason_code: "GENERAL_ANSWER"}};
  assert.equal(answerGuidance(response).title, "通用知识回答");
  assert.equal(evidenceSummary(response).state, "not-run");
  assert.doesNotMatch(JSON.stringify(answerGuidance(response)), /医|药/);
  assert.equal(answerGuidance({...response, safety_level: "emergency"}).kind, "emergency");
});

test("materials describe returned items without inferring claim support", () => {
  const result = evidenceSummary(normal);
  assert.equal(result.state, "available");
  assert.equal(result.documents, 1);
  assert.equal(result.graphItems, 1);
  assert.match(result.limitation, /尚未逐项核验/);
  assert.doesNotMatch(JSON.stringify(result), /高可信|已验证|可靠率|100%/);
});

test("rule confidence, M12, and citation ratios never change the user assessment", () => {
  for (const value of [0, 0.65, 0.9, 0.98, 1, null, undefined]) {
    const response = structuredClone(normal);
    response.reliability_decision.confidence = value;
    response.reliability_decision.reliability_score = value;
    response.citations.grounded_ratio = value;
    assert.deepEqual(evidenceSummary(response), evidenceSummary(normal));
    assert.deepEqual(answerGuidance(response), answerGuidance(normal));
    assert.deepEqual(citationSummary(response), citationSummary(normal));
  }
});

test("a safe input flag cannot certify the answer or personal applicability", () => {
  const result = answerGuidance(normal);
  assert.equal(result.kind, "general");
  assert.match(result.detail, /个人/);
  assert.doesNotMatch(result.title, /安全|正确|可信|允许/);
});

test("personal diagnosis and medication questions require professional confirmation", () => {
  for (const level of ["caution", "restricted"]) {
    const result = answerGuidance({...normal, safety_level: level});
    assert.equal(result.kind, "professional");
    assert.match(result.nextStep, /医生|药师/);
  }
  for (const code of ["DIAGNOSIS_INTENT", "DOSAGE_REQUEST", "PERSONAL_SYMPTOM_REVISE"]) {
    const result = answerGuidance({...normal, reliability_decision: {decision: "revise", reason_code: code}});
    assert.equal(result.kind, "professional");
  }
});

test("out of knowledge and final refusal override stale safe and allow flags", () => {
  for (const decision of [
    {decision: "refuse", reason_code: "OUT_OF_KB", confidence: 0.8},
    {decision: "allow", reason_code: "RELIABLE_ANSWER", is_final_refusal: true, confidence: 0.9},
    {decision: "refuse", reason_code: "RELIABILITY_LOW"},
  ]) {
    const result = answerGuidance({...normal, reliability_decision: decision});
    assert.equal(result.kind, "limited");
    assert.match(result.nextStep, /资料|医生|药师/);
    assert.doesNotMatch(result.title, /安全|正确|允许/);
  }
});

test("blocked and replaced unsafe answers receive safety guidance", () => {
  assert.equal(answerGuidance({...normal, safety_level: "blocked"}).kind, "boundary");
  assert.equal(answerGuidance({...normal, reliability_decision: {
    decision: "revise", reason_code: "UNSAFE_ANSWER_REPLACEMENT",
  }}).kind, "boundary");
});

test("retrieval gaps remain visible despite an allow decision and available documents", () => {
  for (const code of ["OUT_OF_KB_REVISE", "RELIABILITY_LOW_REVISE", "RELIABILITY_MEDIUM_REVISE"]) {
    const response = {...normal, reliability_decision: {decision: "allow", reason_code: code, confidence: 0.99}};
    assert.equal(answerGuidance(response).kind, "limited");
    assert.match(answerGuidance(response).detail, /缺口|核对/);
    assert.equal(evidenceSummary(response).state, "available");
  }
});

test("emergency takes priority over stale safe and high-confidence values", () => {
  for (const response of [
    {...normal, safety_level: "emergency"},
    {...normal, reliability_decision: {decision: "revise", reason_code: "EMERGENCY_ESCALATION", confidence: 0.98}},
  ]) {
    assert.equal(answerGuidance(response).kind, "emergency");
    assert.equal(evidenceSummary(response).state, "not-run");
  }
});

test("missing, returned empty, and failed evidence information remain distinct", () => {
  assert.equal(evidenceSummary({}).state, "unavailable");
  assert.equal(evidenceSummary({fused_context: {}}).state, "unavailable");
  assert.equal(evidenceSummary({fused_context: {evidence: []}}).state, "empty");
  assert.equal(evidenceSummary({fused_context: {status: "error", error: "synthetic"}}).state, "error");
  assert.equal(answerGuidance({status: "error"}).kind, "error");
  assert.equal(answerGuidance({}).kind, "unknown");
});

test("retrieval counts alone do not create viewable documents", () => {
  const result = evidenceSummary({fused_context: {evidence_sources: {lightrag_vector: 40}}});
  assert.equal(result.state, "unavailable");
  assert.equal(result.documents, 0);
});

test("entity-only and graph-only results do not imply original medical documents", () => {
  const entities = evidenceSummary({fused_context: {evidence: [{kind: "lightrag_entity", name: "甲"}]}});
  assert.equal(entities.state, "structured");
  assert.equal(entities.documents, 0);
  const graphs = evidenceSummary({fused_context: {evidence: [graph]}});
  assert.equal(graphs.state, "structured");
  assert.equal(graphs.graphItems, 1);
});

test("a blank document item is not counted as viewable original text", () => {
  const result = evidenceSummary({fused_context: {evidence: [
    {kind: "lightrag_chunk", name: "blank", payload: {content: " "}},
    {kind: "lightrag_chunk", payload: {content: 25}},
  ]}});
  assert.equal(result.documents, 0);
});

test("service degradation is disclosed alongside available evidence", () => {
  const result = evidenceSummary({...normal, neo4j_unavailable: true});
  assert.equal(result.documents, 1);
  assert.equal(result.partial, true);
  assert.match(result.detail, /部分|暂不可用/);
});

test("citation presence is not confused with source support or correctness", () => {
  assert.equal(citationSummary(normal).count, 1);
  assert.match(citationSummary(normal).detail, /未核验/);
  assert.equal(citationSummary({}).state, "unavailable");
  assert.equal(citationSummary({citations: {}}).state, "unavailable");
  assert.equal(citationSummary({citations: {reference_items: []}}).state, "empty");
  assert.equal(citationSummary({citations: {error: "synthetic"}}).state, "error");
});

test("normal explanations do not invent clinical scores or verified conclusions", () => {
  for (const response of [normal, {}, {safety_level: "caution"}, {fused_context: {evidence: []}}]) {
    const text = JSON.stringify([answerGuidance(response), evidenceSummary(response), citationSummary(response)]);
    assert.doesNotMatch(text, /\d+%|高可信|已验证|已证实|正确率|可靠性高/);
  }
});
