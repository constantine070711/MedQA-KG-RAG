# Changelog

All notable changes to MedQA are documented here.

## Planning update - 2026-12-25

- Prioritized development hardening, owner-led local use and feedback fixes before competition materials or online deployment. Added a current capability/limitations guide; no application behavior or completion-count change.

## [Unreleased: v3 batch 18] - 2026-12-25

- Added V3 first-install guidance, private graph configuration template, independent index target and prerequisite checker.
- Added non-overwriting cache migration excluding response histories, plus regression coverage.
- Prepared observed product demos/screenshots and verified graph restoration into fresh isolated Docker volumes.
- Separated source delivery from third-party models/indexes/knowledge images; no formal release or production deployment. See [validation](docs/v3-release-readiness.md).

## [Unreleased: v3 batch 17]

- Moved cold retrieval loading and serialized embedding encoding off the event loop, retaining cancellation/retry behavior.
- Added queue/node timing and real bounded concurrency, cold-load emergency and disconnect recovery measurements.
- Updated household/general homepage examples; fixed Latin device names next to Chinese text.
- Preserved model API comparisons, graph gains/no-gains, empty answers and failures. Human reviews/user tests paused; no medical accuracy claim.
- Consolidated local engineering acceptance in the [report](docs/v3-engineering-acceptance.md).

## [Unreleased: v3 batch 16]

- Added eight Chinese-source nutrition/kitchen topics and21 conditional facts;93 active family facts now served from the separate Docker graph.
- Preserved technical answers when health citations fall back, using structured single-call mixed output and final safety checks.
- Improved facet ranking and source/population scope; retained first-run failures and real API/browser regression results.
- Limited this batch to user-selected tasks1–4; see [actual validation](docs/v3-batch16-practical.md).

## [Unreleased: v3 batch 15] - 2026-12-24

- Added 13 official-source family topics and 38 facts; total 24 topics/78 excerpts and 72 active family graph facts, including Chinese label scope and population conditions.
- Added citation-boundary fallbacks, source withdrawal/conflict maintenance, version checks and local anonymous review preparation.
- Deferred heavy retrieval initialization, recorded actual local model/graph latency and provider token usage; independent quality ratings remain absent.
- Integrated the separate graph/cache into daily v3 startup, with owned Windows process cleanup and preserved original medical environment.
- Preserved first-run failures, actual model/browser checks and authorization limits in the [batch report](docs/v3-batch15-family.md).

## [Unreleased: v3 batch 14] - 2026-12-24

- Added seven attributed nutrition/food safety topics and 28 facts, including scope, source versions and exact excerpts.
- Rebuilt the separate combined Docker graph; verified all 34 active family facts and persistence after container recreation.
- Displayed actual CDC/FDA attribution and linked adjacent citation lines to literal sentence spans, without asserting entailment.
- Distinguished explicit food measurements and GHz from medication dosage patterns, retaining drug/supplement/frequency guards.
- Recorded first-run failures, controlled retrieval comparisons and real model/browser results in the batch report.

## [Unreleased: v3 batch 13] - 2026-12-24

- Bound current clinical graph relationships to exact document sections and resolved legacy source labels through verified local bindings.
- Retained supplied official and clinical excerpts when competing graph results fill the evidence budget.
- Fixed child population filtering and additional dosage wording found in new validation questions.
- Added real Docker browser checks, fixed-question validation reports and a family nutrition/food safety expansion inventory.

## [Unreleased: v3 batch 12] - 2026-12-24

- Added a separate combined knowledge graph Docker image and Compose project with independent ports and persistent volumes, including medical and family health facts.

- Added CDC sleep habits and adult physical activity topics with attributable excerpts and a versioned Neo4j source chain.
- Routed everyday questions to general generation and kept health citations on the health portion of mixed requests. Emergency, crisis and restricted medical handling still take priority.
- Fixed the topic identifier used for statement checks and exposed graph conditions and source locations in the evidence panel.

## [Unreleased: v3 batch 11] - 2026-12-24

- Tightened topic population selection: unspecified diabetes no longer silently
  receives type-2 excerpts; special hypertension and cross-type queries show scope.
- Moved synchronous graph reads off the event loop; bounded queue/processing,
  cleaned disconnected tasks, retried initialization and closed terminal streams.
- Preserved check drafts across cancelled image handoff; added elapsed/timeout
  feedback and next steps without claiming medical correctness.
- Recorded real isolated browser/API/model/embedding and synthetic-image runs.
  Cold ordinary answers remain slow; no production latency or accuracy claim.
- Passed 505 related application +129 evaluation tests, 29 frontend tests, lint/build,
  258 synthetic browser checks and 9 real-browser assertions. Development dataset
  2.0 passed 14/14; reserved validation remains unused. Updated public/local records
  and ADR061–063. Overall 34/47 complete; competition material deferred.
  [Review](docs/v3-batch11-review.md).

## [Unreleased: v3 batch 10] - 2026-12-24

### Added

- User-triggered health-statement checking, limited to two attributed topics,
  with editable sentence drafts, reviewed OCR handoff, one bounded model call,
  exact-quote validation and explicit insufficient/unverified/no-material states.
- Curated simple/detailed topic reading with unchanged explanations and scope,
  two source-backed relation cards, reading size controls and current-view speech.
- Actual API readiness, browser-local OCR, cloud vision, synthetic real-chain
  timing and queue observations. Full deployment cold start and production
  concurrency remain unmeasured; reduced comparison count is not proven speedup.

### Fixed and Verified

- Dialog keyboard focus cycling; speech object callbacks and stop/error states;
  edited/cancelled checks reject stale results. Browser validates source quote
  integrity before displaying machine labels.
- On-demand grouped excerpts reduce repeated pairs; unique exact quote lookup
  resolves incorrect model offsets. Ordinary chat verification stays default-off
  with its existing 12s limit; explicit checks have a separate 25s bound.
- 495 related application checks plus 129 evaluation tests (624), 27 frontend
  tests, lint/production build and 243 browser checks passed locally.
- Actual development model runs show variability between conflict and insufficient
  on the same overstatement. Raw attempts retained; no clinical accuracy claim.
- Four limited-scope feature tasks completed (34/47 overall); performance and
  comprehensive release acceptance remain in progress. Internal/public management
  records synchronized. See [batch review](docs/v3-batch10-review.md).

## [Unreleased: v3] - 2026-12-23

v3 remains a development branch. This entry consolidates batches 1–9 from their
existing reports; it does not declare a release, deployment, or clinical validation.
The earlier v2 unreleased section is retained as historical context.

### Added

- Versioned task checklist, batch acceptance reports, evaluation plan and
  public collaboration/document-maintenance rules in AGENTS.md.
- Early emergency routing before normal generation queue/initialization and
  versioned synthetic safety regressions shared by API and Agent.
- Candidate claims, returned source excerpts, Unicode locations, clickable
  original text, and explicit unverified/unsupported/conflicting states.
- Optional source-entailment review with exact-quote validation, timeout, limits
  and coverage counts. It remains disabled by default.
- Source inventory for 14 curated documents plus two attributed CDC topics;
  six short excerpts and two source/version-backed relationships with update
  impact audit. Existing source gaps remain visible.
- Editable consultation checklists, browser-side opaque image redaction,
  processed-image preview/upload, local clearing and stale OCR response isolation.
- Isolated real retrieval/model/Agent/SSE synthetic checks, retained initial
  failure reports, seven development contracts and six unexecuted reserved tasks.

### Fixed and Changed

- Custom generation prompts preserve retrieved documents and literal braces in
  graph/conversation input at the actual LightRAG formatting boundary.
- Request retrieval mode reaches the Agent/engine; old answers retain their own
  evidence. Failures, new questions and reset do not reuse stale evidence.
- Replaced uncalibrated confidence percentages with separate material, citation
  and personal-applicability explanations.
- Refined homepage tasks, answer order, advanced settings, privacy notices,
  keyboard/modal behavior and responsive layouts.
- Queue and processing stages reflect actual events. Truncated streams,
  dependency failure and cancellation show incomplete state with retained input;
  retry preserves the original mode/history after current settings change.
- Explicit no-results retrieval can use this turn's attributed topic input for
  one generation; dependency failures remain retryable errors.
- Updated Next.js and matching ESLint tooling to 16.5.3. The audit at the update
  date reported zero known vulnerabilities; this is not a future guarantee.

### Verified and Remaining

- Batch 9 recorded 483 application-related checks plus 129 evaluation-module
  checks (612 total), 24 frontend tests, lint/TypeScript/production build, and
  206 synthetic-API browser checks. These are cited historical results, not
  rerun by this documentation consolidation.
- Final real-provider synthetic checks covered facts, empty retrieval and conflict:
  one model call per nonempty case, none in the empty case. They exclude ingestion
  entity extraction, live Neo4j and clinical effectiveness.
- Product baseline 9000ce0 passed both jobs in
  [CI 51362146652](https://github.com/constantine070711/MedQA-KG-RAG/actions/runs/51362146652).
- Independent clinical labels, unfamiliar-user testing, controlled architecture
  comparisons and mainstream-AI comparisons remain pending. No medical accuracy
  percentage or superiority claim is established.
- Internal management records were brought up to v3 and remain local under the
  existing visibility policy. Ongoing duties are documented in
  [project management](docs/project-management.md).

See the [checklist](docs/v3-execution-checklist.md),
[batch 9 review](docs/v3-batch9-review.md),
[evaluation plan](docs/v3-evaluation-plan.md), and
[development history](docs/development-history.md) for scope and evidence.

## [Unreleased] - 2026-11-11

### Added

- Deterministic three-layer refusal and answer-safety analysis covering
  question intent, answer content, and final policy action.
- Fixed safe-response replacement for concrete dosage or definitive-diagnosis
  answers, plus fixed emergency-care responses.
- Versioned evaluation policy `2026-11-09-three-layer-v1` with dataset schema
  version `1.1`.
- Backend AI image recognition at `POST /api/vision/extract` using an
  OpenAI-compatible multimodal model, configured through `VISION_*` variables.
- Automatic browser fallback from AI image recognition to local Tesseract OCR.
- Image signature and 8 MB size validation, editable extraction output, and
  recoverable provider/response errors.
- Vision endpoint contract tests and CI coverage.

### Changed

- Safe restricted dosage and diagnosis answers now use `revise` with a medical
  disclaimer instead of unconditional refusal.
- Concrete dosage, dose frequency, or definitive diagnosis is replaced before
  display; blocked and out-of-knowledge-base cases still refuse.
- Removed legacy `safe_medication_answer` and runtime QID overrides. Expected
  refusal labels are now explicit in the dataset: 9 -> 6, so old M7 results are
  not directly comparable.
- The image dialog now offers explicit AI vision and local OCR modes, with
  separate privacy copy.
- README, architecture, deployment, and image-recognition documentation now
  describe the hybrid workflow.

### Verified

- Refusal, reliability, Agent, evaluation, evidence-fusion, API, UI, deployment,
  and monitoring suites: 452 tests passed.
- The same dose question now consistently reaches `revise` for safe, unsafe, and
  terse answers; unsafe dosage text is not displayed.
- Backend vision/API/tooling/deployment tests: 25 passed.
- Python compilation, Web ESLint, and Next.js production build passed.
- Real-image DeepSeek multimodal compatibility and recognition quality are not
  yet verified.

## [2.0.0] - 2026-10-25

### Added

- Authentic development timeline covering v1 and v2 implementation.
- Public documentation index and synchronized v2 architecture, capabilities,
  testing counts, limitations, and future-work sections.
- Production API and standalone Next.js container images, three-service Compose
  orchestration, one-time Neo4j/LightRAG initializer, health checks, and
  deployment documentation.
- Next.js 16 + TypeScript evidence workspace in `web/`.
- FastAPI v2 service in `api/` with SSE workflow events.
- Streaming answer events, workflow-stage status, and cancellation.
- Evidence inspector for safety level, reliability, source coverage, citations,
  and Neo4j triples.
- Controlled medical tool layer with HTTP execution and browser tool traces.
- MCP stdio server exposing five read-only retrieval tools.
- Browser-native Mandarin voice input and answer playback with selectable
  Chinese voices, quality-aware automatic ranking, and persisted preferences.
- Browser-local Chinese/English OCR for drug boxes and report images.
- Responsive desktop and mobile layouts with a dedicated evidence drawer.
- Current 1920x1080 v2 workspace and evidence screenshots in the README.
- v2 safe-generation mode that prevents unsolicited dosage details.

### Changed

- `requirements.txt` now includes FastAPI and Uvicorn.
- Public README clone and startup instructions target the real repository.

### Preserved

- v1.0.0 remains available through the matching Git tag.
- The original Streamlit interface remains in `app/` for reference.

## [1.0.0] - 2026-09-01

### Added

- Initial public release of the MedQA KG + RAG system.
- LightRAG hybrid retrieval, Neo4j graph evidence, LangGraph workflow.
- Safety classification, reliability decisions, citations, and monitoring.
- Streamlit interface and knowledge-graph visualization.
