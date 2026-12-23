# v3 候选结论与证据结构

验证日期为 2026-12-23，对应 V3-TRUST-02。

本文记录第六批的结构基线。第七批新增可选机器核验、摘录与运行统计，沿用兼容的 1.0 契约，新增字段均为可选。当前状态与已知误判见 [原文支持关系机器核验](v3-claim-verification.md)，核验默认关闭，不能将本文的历史“全部未核验”描述当作开启核验后的实际行为。

## 当前能力

常规 Agent 的最终响应新增 `answer_evidence`，流式 API 在 `final.response` 中原样返回。前端增加相同的可选类型，旧响应仍可使用。构建发生在安全处理、拒答替换与免责声明追加之后，所有位置均指向用户最终看到的回答。

当前以确定性的句子切分提取候选结论，尚未实现医学关键结论的语义筛选。每条候选保留原文，不重写模型回答，不增加模型、数据库或网络调用。引用明确指向本轮资料时，记录可供后续核验的候选关联。

资料存在、引用关联、原文支持结论和个人适用性分别记录。本批所有结论和关联的核验状态均为 `unverified`，个人适用性均为 `not_assessed`。这些状态不会被内部高分、实体同名、引用存在或文件名相似升级。

## 字段契约 1.0

| 字段 | 含义与约束 |
|---|---|
| `schema_version` | 当前固定为 `1.0` |
| `status` | `ready` 表示已有候选句，`empty` 表示未提取到候选句，`not_applicable` 表示当前为拒答、安全替换或求助提示；均不表示医学可信程度 |
| `answer_sha256` | 最终回答 UTF-8 文本的 SHA-256，用于校验位置对应的文本版本，不含医学评分含义 |
| `offset_unit` | 固定为 `unicode_code_point`，所有文本位置均为左闭右开区间 |
| `retrieval_state` | `available` 有有效资料，`empty` 返回列表但无有效资料，`missing` 未返回列表，`error` 融合异常，`not_run` 急症或安全拦截未检索 |
| `claims[]` | 本轮候选结论，含局部 ID、原始文本、回答中起止位置、资料关联、未解析引用、核验与适用性 |
| `sources[]` | 本轮有效资料，含局部 ID、原融合条目 ID、资料类型、片段、位置、来源文件、检索来源与已返回的元数据 |
| `extraction` | 切分方法、截取前候选数量、实际返回数量、资料数量及截断标志 |
| `limitations` | 明确记录句子候选、未核验支持关系、未评估个人适用性以及跳过不支持的区块等限制 |

`claims[].evidence_links[]` 使用 `source_id` 指向同一响应内的 `sources[].id`。`C1`、`S1` 等 ID 仅在当前响应内有效，不能跨回答关联。旧回答与新回答继续通过既有消息编号隔离。

### 候选句与位置

候选按句末标点和换行切分，保留句末紧邻的数字引用或来源标签。列表编号和 Markdown 标题不作为结论内容，已识别的参考区、代码块、竖线开头表格、分隔线与固定医疗免责声明跳过。小数不会按小数点切开。

最多返回前 24 条候选，`candidate_count` 记录截取前数量，`truncated` 说明是否截断。这里的“前 24 条”没有重要性排序含义。复杂 Markdown、缩写、跨段落表述或一句中的多条医学主张尚未做语义解析。

`start`、`end` 定位到最终回答原始 Markdown，不是渲染后的 DOM。Python 可以使用 `answer[start:end]`；JavaScript 应使用 `Array.from(answer).slice(start, end).join("")`，避免 emoji 等字符导致 UTF-16 索引偏差。

### 资料与位置

仅非空字符串文档内容成为 `document_excerpt`。图谱节点、三元组、实体和关系为 `structured_record`，其 `excerpt` 为空，不将结构化记录冒充医学原文。原融合条目通过 `evidence_id` 追溯，检索来源通过 `provenance` 保留。

文档 `excerpt` 最长 1200 个 Unicode 码点，`excerpt_truncated` 记录截断。`location.start/end` 指向返回的 chunk 内部，`offset_basis` 为 `returned_chunk`，不冒充完整 PDF、网页或原始文档位置。`chunk_id`、页码和章节仅保留返回值。最多返回 100 条资料，超出时记录 `sources_truncated`。

`metadata` 预留 `title`、`institution`、`version`、`published_at` 与 `url`。当前仅复制资料 payload 中明确返回的同名字段，缺失或 unknown 值为 `null`，不从文件名、检索引擎名或模型回答推断权威机构、版本或链接。远端 URL 不在本批访问或校验。

### 关联规则

- 回答句内的 `[N]` 必须对应唯一的 `citations.reference_items[].index`，并且其 `source_file` 与本轮资料的 `file_path` 完全一致，才记录 `explicit_citation_file`。引用分析异常、重复序号或路径缺失时不关联。
- `[来源: 完整路径]` 与本轮资料路径完全一致时记录 `explicit_source_tag`。不做 basename、别名、子串或路径模糊匹配。
- 同一文件有多个返回片段时，全部作为候选资料，不能由文件级引用推断具体支持片段。
- 未匹配的显式引用进入 `unresolved_citations`。没有显式引用则保留空关联，不能自动当作“没有依据”或“结论错误”。

现有引用分析仍可能依据实体映射回填文件路径。新关联仅忠实记录这条路径关系，即使路径精确相同也保持 `unverified`，不继承旧 `grounded_ratio` 的肯定含义。

### 核验与个人适用状态

| 状态 | 可检验定义 | 本批是否产生 |
|---|---|---|
| `unverified` | 尚未执行结论与具体原文的支持关系核验，`method=none`，有明确说明 | 是，所有候选及关联均为此状态 |
| `supported` | 后续核验记录明确方法和理由，具体原文支持该项主张及其条件 | 否，预留给 V3-TRUST-03 |
| `contradicted` | 后续核验定位到与该项主张冲突的原文，并说明冲突 | 否，预留给 V3-TRUST-03 |
| `insufficient` | 已检查对应资料，但原文仅相关或不足以支持这项主张 | 否，预留给 V3-TRUST-03 |

每条结论和每条资料关联均有独立的 `verification`，便于后续区分一条结论的不同资料。无论支持关系如何，`applicability.status=not_assessed` 独立表达个人情况尚未评估。后续状态升级需要具体原文、方法与理由，不能只更换标签。

### 拒答、急症与异常

拒答、安全替换、急症和安全拦截返回 `not_applicable`，不从已被替换的原始生成内容提取医学结论或关联。普通拒答仍保留真实的资料返回状态与数量，资料本身继续位于 `fused_context`。急症与安全拦截记录 `not_run`。

融合失败时不使用残留资料建立关联，候选句仍可保留并标为未核验。正常 API 错误事件没有完整回答，不要求生成该结构；旧响应缺失此字段也不能视作已核验。

## 调用示例

以下为纯合成数据，不表达医学结论。

```python
from src.answer_evidence import build_answer_evidence

bundle = build_answer_evidence(
    answer="合成结论。[来源: docs/example.md]",
    fused_context={"evidence": [{
        "id": "chunk::example",
        "kind": "lightrag_chunk",
        "payload": {
            "chunk_id": "example",
            "content": "合成资料原文。",
            "file_path": "docs/example.md",
        },
    }]},
)
assert bundle["claims"][0]["evidence_links"][0]["source_id"] == "S1"
assert bundle["claims"][0]["verification"]["status"] == "unverified"
```

实现见 [构建模块](../src/answer_evidence.py)、[Agent 接入](../src/agent.py)、[共享急症响应](../src/medical_core/emergency.py) 与 [Web 类型](../web/src/lib/types.ts)。前端本批只接收结构，点击结论查看原文的交互属于 V3-TRUST-04。

## 验证记录

新增 36 项测试，包含 [29 项结构回归](../tests/test_answer_evidence.py) 和 [7 项集成检查](../tests/test_answer_evidence_integration.py)。覆盖 Unicode 位置、片段截断、来源缺失、路径与数字引用歧义、仅图谱资料、未核验状态、免责声明、安全替换、急症零初始化、三个实际 LangGraph 入口、实际 HTTP SSE 传输、多轮历史与并发隔离。

与既有相关后端回归合并执行共 566 项通过，0 跳过，其中应用与接口等 437 项、评价目录 129 项。所有外部检索与模型边界使用合成依赖，实际 LangGraph 与 HTTP SSE 代码已执行。没有调用真实模型、Neo4j 或 OCR，没有完成医学专业复核。

```powershell
./venv/Scripts/python.exe -B -m unittest tests.test_agent tests.test_evidence_fusion tests.test_api_v2 tests.test_api_vision tests.test_v2_tools tests.test_deployment tests.test_retrieval_prompt tests.test_emergency tests.test_emergency_api tests.test_emergency_agent tests.test_retrieval_modes tests.test_eval_phase6 tests.test_app_ui tests.test_monitoring tests.test_ratelimit tests.test_answer_evidence tests.test_answer_evidence_integration -q
./venv/Scripts/python.exe -B -m unittest discover -s evaluation -p 'test_*.py' -q
```

新模块 Ruff 检查与格式检查、严格 mypy 检查通过。Web lint、15 项现有前端测试、TypeScript 与生产构建通过。本批没有页面交互改动，未重跑上一批的 72 组浏览器检查，不将其计为本批验收。CI 增加轻量结构、HTTP SSE 和急症接口检查；完整 Agent 集成在本地完整依赖环境验证。

远端结果见 [v3 CI 列表](https://github.com/constantine070711/MedQA-KG-RAG/actions/workflows/v2-ci.yml?query=branch%3Av3)。未部署线上，未宣称已实现医学结论自动核验。
