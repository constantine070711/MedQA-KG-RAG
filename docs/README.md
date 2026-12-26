# Documentation Index

[项目目录](../README.md#目录) · [RAG 与图谱工作流程](../README.md#6-rag--knowledge-graph-工作流程) · [Agent](../README.md#7-agent-workflow) · [实验结果](../README.md#18-evaluation--实验结果) · [首次安装](v3-installation.md) · [实际评测](v3-engineering-acceptance.md) · [开发进度](v3-execution-checklist.md)

**阅读和追问**　首页直接提问、核实说法或识别图片，并说明通俗解释、原文依据和适用边界。每次只展示选中的一问，可从旧问题继续追问，也可另开新问题。专题说明可以逐句对照原文、摘记或引用追问。回答完成后提供推荐追问和本页反馈入口。摘记带出处和适用范围，仅存于当前页面，刷新或清空会话后消失。右栏固定三项检索计数，窄屏通过“查看本次依据”打开资料。回答生成期间可用“停止生成”取消当前 SSE 读取，同一次点击不会重复提交原问题。参见[开发与本地试用](v3-local-development.md)。 摘记可回到原句，未发送的草稿和所引用的说明按问题分别保留。


## Start Here

- [V3 current development and local trial](v3-local-development.md): capabilities, remaining engineering concerns, owner testing and deployment scope.

- [V3 first installation and operations](v3-installation.md): independent cache/config, graph build, troubleshooting and asset delivery scope.
- [V3 product demo and architecture](v3-demo-guide.md): observed household tasks, screenshots, source lookup and limitations.
- [V3 release preparation checks](v3-release-readiness.md): fresh volume restore and actual installation validation, without public deployment.

- [v3 local engineering acceptance](v3-engineering-acceptance.md): UX copy, API comparisons, cold responsiveness,37/47 scope and paused human evaluation.

- [v3 batch16 domestic family knowledge](v3-batch16-practical.md):21 new facts, mixed answers, real failures, regression and Docker update; tasks1–4 only.

- [v3 batch 15 family knowledge](v3-batch15-family.md) records 13 new topics, current 72 active graph facts, real checks, failures and remaining human review.
- [Daily startup, source maintenance and anonymous review](v3-family-operations.md) provides reproducible commands and local evaluation steps.

- [v3 nutrition and food safety expansion](v3-batch14-nutrition.md) records seven implemented topics, 28 new facts, Docker persistence, actual failures and remaining source gaps.

- [Family knowledge inventory and next expansion](v3-family-knowledge-roadmap.md) lists existing topics, delivered nutrition/food safety coverage and remaining additions.
- [v3 batch 13 review](v3-batch13-review.md) records clinical source repair, real Docker/model checks and first-run validation failures.

- [v3 combined graph Docker](v3-docker-knowledge.md) describes the separate image, volumes, local credentials and start/stop commands.

- [v3 family health and general questions](v3-knowledge-expansion.md) covers the architecture audit, source review, isolated import and evaluation.

- [v3 batch 11 product hardening](v3-batch11-review.md) records real browser/API
  flows, population boundaries, cancellation, queue limits and remaining latency.

- [v3 batch 10 review](v3-batch10-review.md) records explicit health-statement checks,
  curated reading/relations, accessibility, actual model variability and acceptance.
- [v3 performance record](v3-performance-review.md) separates real model/vision timings,
  API readiness, browser OCR, controlled queue tests and unmeasured deployment scope.

- [Project management](project-management.md) explains development logs, local
  records, public reports and the update workflow required for every batch.
- [Changelog](../CHANGELOG.md) summarizes v3 behavior changes and known limits.
- [v3 execution checklist](v3-execution-checklist.md) tracks the upgrade tasks,
  acceptance criteria, and actual validation progress.
- [v3 dependency security update](v3-dependency-security.md) records the framework
  upgrade, advisory sources, and production browser validation.
- [v3 emergency routing](v3-emergency-routing.md) records urgent-help routing,
  shared safety rules, synthetic regressions, and verification limits.
- [v3 retrieval and answer evidence](v3-retrieval-evidence.md) records request
  modes, per-answer evidence selection, and browser regression results.
- [v3 answer reference explanations](v3-answer-reference.md) records evidence
  availability, personal applicability, internal score meanings, and UI checks.
- [v3 claim and evidence contract](v3-claim-evidence-contract.md) defines candidate
  claims, exact source locations, unverified links, and streaming API checks.
- [v3 source entailment verification](v3-claim-verification.md) records optional
  machine review, quote validation, actual model results, and known mistakes.
- [v3 product review](v3-user-experience-review.md) records the source inventory,
  clickable excerpts, homepage, data flow notices, screenshots and review steps.
- [v3 batch 9 review](v3-batch9-review.md) records attributed topics, live synthetic
  chain checks, retry, consultation checklists and image redaction.
- [v3 evaluation plan](v3-evaluation-plan.md) separates development contracts,
  reserved validation tasks and missing clinical labels.
- [README](../README.md): project overview, setup, runtime commands, and
  evaluation summary.
- [Architecture](../ARCHITECTURE.md): current v3 evidence, safety and privacy
  additions over the v1/v2 application and tool layers.
- [Development history](development-history.md): implementation timeline from
  v1 through the current v3 development batches.
- [v2 Architecture](v2-architecture.md): FastAPI, SSE, MCP, voice, and AI/local image recognition
  details.

## v2 Runtime

- [MCP tools](v2-mcp-tools.md)
- [Voice interaction](v2-voice.md)
- [Image recognition and OCR fallback](v2-report-ocr.md)
- [Deployment](deployment.md)
- [Windows Docker troubleshooting](windows-docker-troubleshooting.md)

## Data and Evaluation

- [Data sources](../data/SOURCES.md)
- Historical evaluation outputs: `data/eval/`; versioned v3 reports: `evaluation/`
- API contract tests: `tests/test_api_v2.py`
- Vision endpoint tests: `tests/test_api_vision.py`
- Tool and MCP tests: `tests/test_v2_tools.py`
