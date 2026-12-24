# MedQA Development History

This timeline is a public, condensed record of work retained in the project
development logs, phase reports, evaluation artifacts, and later Git history.
It is not a retroactive reconstruction of Git commit timestamps.

## 2026-12-25: Development and local testing first

Following the owner's clarified sequence, development hardening and local trial precede competition materials and online deployment. Added a [current-state guide](v3-local-development.md), separated the eight uncompleted validation/future tasks from coding gaps, and retained39/47. Documentation only; no new model tests or medical-quality claims.

## 2026-12-25: V3 installation and demo preparation

Added independent-cache preparation/checks, index target option, V3 configuration template and first-install operations. Recorded real household task screenshots and fresh Docker volume recovery (93 active facts,810 nodes/983 relations); retained failed smoke-test waiting logic and corrected it. Full scope and new-environment checks are in the [batch18 record](v3-release-readiness.md). Public release and human evaluation remain outside this batch.

## V3 batch17: Engineering acceptance

38d49e7 moved cold retrieval/encoding off the event loop and aligned household/general copy. Real API comparisons, graph/no-graph retrieval, bounded capacity/recovery checked with failures retained. Backend866/frontend30/daily24/24, human evaluation paused. EVAL03/PERF01/REL01 accepted within local/API scope, total37/47. [Limits](v3-engineering-acceptance.md).

## V3 batch16: Domestic family knowledge and mixed answers

23d018a added8 topics/21 facts and structured single-call mixed answering;9bdd26f retained independent technical sentences after a browser failure. Daily v3 and the isolated Docker now serve93 family facts. Scope is user-selected tasks1–4;863 backend/evaluation checks, real regression24/24, final daily7/7 and browser6 assertions are separated from clinical evaluation. [Report](v3-batch16-practical.md).

## 2026-12-24: V3 family sources and daily integration

Implementation2bf0915 added13 topics/38 facts, citation/source governance, deferred retrieval loading and local evaluation tooling;2ff983b/cf7398d fixed Windows worker cleanup. Fast-forward integrated daily v3 with the independent Docker graph and cache. Current family72 facts, official24 topics/78 excerpts. Actual checks and unresolved human/professional review are recorded in [batch15](v3-batch15-family.md); no production release or clinical accuracy claim.

## 2026-12-24: V3 nutrition and food safety expansion

Added seven official-source topics and 28 facts in 0d29ada; rebuilt the independent combined Docker graph to 34 active family facts. Preserved original medical data, source/prompt checks, initial model/browser failures and regression records. See [batch 14](v3-batch14-nutrition.md) for actual results, source jurisdiction and remaining review work.

Early implementation was logged in the team's phase reports before the public
repository was initialized. Public Git history starts with the v1.0.0 release
on 2026-09-01; later v2 work is preserved through branches, pull-request-style
merges, CI runs, and release tags.

## 2026-07-24: Environment and RAG MVP

- Defined the medical knowledge assistant scope and safety boundary.
- Selected LightRAG 1.5.4, DeepSeek API, local bge embeddings, and a
  file-backed vector store.
- Built the first document-to-vector-to-answer loop.
- Recorded the decision to use a deterministic safety layer instead of relying
  only on model instructions.

## 2026-07-25: Modular Core and Knowledge Base

- Refactored the prototype into `src/` modules.
- Added medical entities, relations, safety classification, and document
  metadata.
- Standardized disease and drug Markdown records.
- Added the first validation and regression scripts.

## 2026-07-26: Data Pipeline and Retrieval Evaluation

- Built the Adapter -> Transformer -> Validator -> Writer knowledge pipeline.
- Added metadata provenance and a vector-store abstraction.
- Added a 28-question evaluation set and initial M1-M7 metrics.
- Decided not to introduce ChromaDB after LightRAG 1.5.4 storage changes.

## 2026-07-27 to 2026-08-13: Reliability and Safety Metrics

- Added retrieval entity/chunk metrics, faithfulness judging, citation
  extraction, and citation grounding checks.
- Added deterministic uncertainty signals and reliability rules.
- Introduced `allow / revise / refuse` terminal decisions.
- Added refusal evaluation and adversarial out-of-knowledge-base questions.
- Reached the first stable safety and reliability baseline.

## 2026-08-16: Neo4j Knowledge Graph

- Added a Neo4j Community Docker service and idempotent schema bootstrap.
- Imported the LightRAG graph layer and curated disease/drug layer.
- Implemented parameterized, read-only Cypher retrieval with bounded paths.
- Added evidence fusion across LightRAG and Neo4j.
- Verified structured TREATS and HAS_COMPLICATION evidence.

## 2026-08-17: LangGraph Agent and Streamlit UI

- Added the seven-node `MedQAAgent` LangGraph workflow.
- Enforced zero generation on blocked inputs and one generation on allowed
  inputs.
- Added the Streamlit chat interface, evidence display, multi-turn history, and
  pyvis graph visualization.
- Completed regression coverage for safety, retrieval, graph degradation, and
  UI behavior.

## 2026-08-22: Multi-turn Memory

- Audited checkpointer-based memory and rejected it due to cross-turn state
  contamination risk.
- Implemented a bounded conversation context that cannot enter retrieval,
  evidence, citations, or the reliability gate.
- Verified pronoun resolution while preserving blocked and refusal behavior.

## 2026-08-25 to 2026-08-26: Final v1 Validation and Observability

- Completed a real-environment acceptance run with Neo4j, Streamlit, actual
  LLM calls, browser checks, and the full regression suite.
- Added the v1 knowledge-graph visualization fixes and multi-turn UI polish.
- Added structured monitoring with request IDs, JSONL logs, redaction, metrics,
  and rotation.
- Evaluated CBLUE adaptation and reranker experiments; both remained isolated
  because measured production benefit was insufficient.

## 2026-09-01: Public v1 Release

- Published the Streamlit application, architecture documentation, evaluation
  code, tests, data-source records, and MIT license.
- Recorded the v1 source state as tag `v1.0.0`.
- Preserved the known limitations of the rule-based safety layer and small
  curated graph instead of presenting them as production guarantees.

## 2026-10-19: v2 Application Release

- Added FastAPI SSE streaming and a Next.js 16 + TypeScript evidence workspace.
- Added workflow-stage events, evidence inspection, responsive desktop/mobile
  layouts, and a stricter v2 generation policy for medication details.
- Added five read-only MCP tools and a real stdio protocol test.
- Added browser tool traces, Mandarin voice input, answer playback, and local
  Chinese/English image OCR.
- Added GitHub Actions for API contract tests and frontend lint/build.

## 2026-11-03: Backend AI Vision with Local OCR Fallback

- Added `POST /api/vision/extract` for validated image upload and
  OpenAI-compatible multimodal extraction.
- Added explicit AI vision and local OCR modes in the image dialog, with
  automatic fallback when the vision request fails.
- Added `VISION_*` configuration while reusing DeepSeek credentials by default.
- Added vision endpoint contract tests and included them in v2 CI.
- Updated README, architecture, OCR, and deployment documentation.
- Real-image provider compatibility and recognition quality remain to be tested
  by the user with representative medical images.

## 2026-11-11: Three-Layer Answer-Safety Policy

- Replaced the former keyword-only refusal behavior with a deterministic
  three-layer policy: question intent, answer-content safety, and final action.
- Safe restricted answers can now be returned with a disclaimer; concrete
  dosage or definitive-diagnosis content is replaced with a fixed safety
  response, and emergency questions use a fixed urgent-care response.
- Removed the legacy `safe_medication_answer` bypass and runtime QID overrides.
- Versioned the evaluation dataset policy as
  `2026-11-09-three-layer-v1`; the six expected refusals are now explicit in the
  dataset.
- Verified 452 tests, local API/Web health, and Neo4j graph access.

## 2026-12-21: v3 Evidence Transport, Dependencies and Emergency Routing

- Started v3 from v2 commit 8bdc173 and established a versioned checklist
  and CI coverage. Fixed custom-prompt document injection and escaped dynamic
  graph/conversation text (2595fcd, d80e1c5, e6e3d49).
- Updated Next.js/ESLint tooling to 16.5.3 and verified fresh installation,
  dependency audit and browser flows (6036ef2).
- Moved emergency routing before normal generation queue/initialization, shared
  Agent/API behavior and removed misleading urgent-answer labels (209d21d).
- The [checklist](v3-execution-checklist.md),
  [dependency report](v3-dependency-security.md), and
  [emergency report](v3-emergency-routing.md) preserve per-batch counts and limits.

## 2026-12-23: v3 Evidence, User Flows and Attributed Topics

| Batch | Result | Commits and evidence |
|---|---|---|
| 4 | Request mode propagation and per-answer evidence isolation | ea4f5a4; [retrieval report](v3-retrieval-evidence.md) |
| 5 | Material, citation and applicability explanations instead of uncalibrated probabilities | 5b15845; [answer reference](v3-answer-reference.md) |
| 6 | Versioned candidate-claim provenance for the final visible answer | e4fdeb1; [evidence contract](v3-claim-evidence-contract.md) |
| 7 | Optional, default-off source-entailment review and actual synthetic model evaluation | 4687625; [verification report](v3-claim-verification.md) |
| 8 | Source inventory, clickable excerpts, homepage, privacy and responsive/keyboard checks | 350c5f3, 352f31f, 31c94af; [product review](v3-user-experience-review.md) |
| 9 | Two CDC topics, relationship audit, real synthetic chain, retry, consultation checklist, image redaction and baseline | 39a4ff0, 2ee11eb, 9000ce0; [batch review](v3-batch9-review.md) |

Batch 9 recorded 612 related backend/evaluation checks, 24 frontend tests and 206
browser checks. These counts have distinct scopes and are not cumulative across
batches or measurements of medical accuracy. Three final synthetic real-model
scenarios retained retrieved documents, actual model inputs and final responses;
empty retrieval made no model call. Earlier failed seed-flush and HTML extraction
attempts were retained with explanations.

The checklist reached 30/47 completed tasks. Homepage understanding by unfamiliar
users, independent medical review, controlled architecture comparisons and
mainstream-AI comparisons remain pending; six reserved validation tasks were not
executed. No main merge or production deployment was performed in these batches.

## 2026-12-23: Management Record Consolidation

- Backfilled the local log, status, handoff and ADR 050–057 from existing commits,
  reports and artifacts. Backfill dates are explicit; historical records remain.
- Updated public changelog, architecture, checklist and document index.
- Added [project-management responsibilities](project-management.md) and root
  AGENTS.md so future batches update both public and local records.
- This batch changes documentation only. Link/consistency/diff checks apply;
  previous application/model results are cited, not rerun or relabeled.

## 2026-12-24: Explicit Source Checks and Curated Reading

- Added user-confirmed health-statement checking for two existing attributed
  topics, reviewed OCR handoff, exact-quote validation and bounded provider calls.
- Added independent curated reading/relations, 16/20/24px controls and current-view
  speech with cancellation, stale-callback handling and unsupported/error fallback.
- Measured real synthetic chain, API readiness, local OCR, cloud vision and
  controlled queue behavior. Retained timeouts and changing model judgments;
  no evidence of a controlled end-to-end speedup or clinical correctness rate.
- Local acceptance: 624 related backend/evaluation checks, 27 frontend tests and
  243 browser checks. Four feature tasks completed (34/47); full performance and
  release acceptance remain in progress. [Review](v3-batch10-review.md).
- Updated local log/status/handoff and ADR058–060 alongside public records.

## Public Evidence

The latest product-hardening batch is recorded below; older public baselines remain
historical evidence.

## 2026-12-24: Real Product Flow and Recovery Hardening

- Tightened topic population boundaries and explained scope in prompts and UI.
- Moved sync graph reads to a worker, bounded queue/processing, cleaned disconnected
  tasks and stream readers, and protected/retried initialization.
- Executed real isolated browser/API/model and synthetic-image HTTP checks. Retained
  slow first responses and classification variability; no clinical scoring.
- 634 related backend/evaluation checks, 29 frontend and 258 synthetic browser
  checks passed; 9 real-browser assertions plus one recorded model display.
- Updated local records, ADR061–063 and public documentation. Product-first scope;
  competition material deferred. [Batch 11 review](v3-batch11-review.md).

Latest product baseline: 88751e3 on v3; API/Web [CI 51392557684](https://github.com/constantine070711/MedQA-KG-RAG/actions/runs/51392557684) both succeeded. Internal and public records were synchronized. Later documentation-only commits require their own CI result.

## 2026-12-24: v3 Family Health Expansion

Built and ran the separate medqa/neo4j-v3-knowledge image with its own Compose project, ports and persistent volumes. The combined graph contains 424 nodes and 467 relationships. [Docker setup and checks](v3-docker-knowledge.md)

Added two attributed subjects and a versioned Neo4j fact-to-source chain. The same conversation supports general model responses, family health excerpts and mixed questions. The isolated comparison separates the effect of adding documents, adding graph facts and ranking the documents. [Expansion report](v3-knowledge-expansion.md)

## 2026-12-24: Clinical Source Resolution and New Questions

Bound clinical graph citations to the current document sections and retained supplied excerpts through final evidence limits. New questions exposed source truncation, population and dosage-routing defects, which were fixed with initial failures retained. [Batch report](v3-batch13-review.md) · [Knowledge inventory and next scope](v3-family-knowledge-roadmap.md)

## Historical Public Baselines

- Git tags: `v1.0.0`, `v2.0.0`
- Current development branch: `v3`; preserved application history: `v2`
- CI workflow: `.github/workflows/v2-ci.yml`
- Architecture: [ARCHITECTURE.md](../ARCHITECTURE.md)
- Current v2 design: [v2-architecture.md](v2-architecture.md)
- Evaluation outputs: historical `data/eval/`; versioned v3 artifacts: `evaluation/`
- Current product baseline: `9000ce0`
- Product CI: [51362146652](https://github.com/constantine070711/MedQA-KG-RAG/actions/runs/51362146652)
- Current plan: [v3 checklist](v3-execution-checklist.md); [management guide](project-management.md)


本批产品提交：后端ddb25f9、前端a4d671b；验证与文档提交在其后记录。远端CI以当前推送的实际运行结果为准。
