<div align="center">

# 🩺 MedQA — 医疗知识图谱 + RAG 智能问答系统

**Medical Knowledge Graph + Retrieval-Augmented Generation QA System**

读懂健康知识，逐句核对原文，带着出处继续问。

![Python](https://img.shields.io/badge/Python-3.11-blue) ![Next.js](https://img.shields.io/badge/Next.js-16-black) ![TypeScript](https://img.shields.io/badge/TypeScript-5-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-SSE-009688) ![MCP](https://img.shields.io/badge/MCP-Tools-6f42c1) ![LightRAG](https://img.shields.io/badge/LightRAG-1.5.4-green) ![LangGraph](https://img.shields.io/badge/LangGraph-Agent-purple) ![Neo4j](https://img.shields.io/badge/Neo4j-Graph-blue)

[![MedQA CI](https://github.com/constantine070711/MedQA-KG-RAG/actions/workflows/v2-ci.yml/badge.svg?branch=main)](https://github.com/constantine070711/MedQA-KG-RAG/actions/workflows/v2-ci.yml) [![License](https://img.shields.io/badge/Code-MIT-6455CF)](LICENSE)

[技术架构](#5-系统架构) · [七节点工作流](#7-agent-workflow) · [安装运行](#13-环境要求) · [实验结果](#18-evaluation--实验结果) · [全部文档](docs/README.md)

</div>

![MedQA v3 首页，提供提问、核实说法、识别图片和家庭健康示例](docs/images/v3/home.png)

食品包装上写的是钠，怎么换算成盐？高血压和脑卒中有什么关系？MedQA 把这类问题的通俗解释、原文片段和适用条件放在同一个页面。你可以选中一句说明，查看出处、存为摘记，再追问它适用于哪些人。

> [!IMPORTANT]
> MedQA 用于学习和查阅健康知识，不能替代医生诊断、处方或急救。检索到来源后，仍需核对原文是否支持这句话，以及它是否适用于个人情况。遇到紧急情况请立即联系当地急救服务。

---

## 目录

- [1. 项目简介](#1-项目简介)
- [2. 项目背景](#2-项目背景)
- [3. 核心功能](#3-核心功能)
- [4. 技术栈](#4-技术栈)
- [5. 系统架构](#5-系统架构)
- [6. RAG + Knowledge Graph 工作流程](#6-rag--knowledge-graph-工作流程)
- [7. Agent Workflow](#7-agent-workflow)
- [8. 医疗安全机制](#8-医疗安全机制)
- [9. Evidence / Citation（证据与引用）](#9-evidence--citation证据与引用)
- [10. Memory 多轮对话](#10-memory-多轮对话)
- [11. 可观测性（Monitoring）](#11-可观测性monitoring)
- [12. 项目结构](#12-项目结构)
- [13. 环境要求](#13-环境要求)
- [14. 安装](#14-安装)
- [15. 配置](#15-配置)
- [16. 启动](#16-启动)
- [17. Demo 示例问题](#17-demo-示例问题)
- [18. Evaluation / 实验结果](#18-evaluation--实验结果)
- [19. 项目亮点](#19-项目亮点)
- [20. 当前限制](#20-当前限制)
- [21. 后续规划（Future Work）](#21-后续规划future-work)
- [22. License](#22-license)
- [23. Disclaimer（免责声明）](#23-disclaimer免责声明)

---

## 1. 项目简介

**MedQA** 是面向中文医疗和家庭健康问题的开源问答系统。它将 **LightRAG** 的文档与图检索、**Neo4j** 的结构化关系和可逐句查阅的专题资料接入同一个 **LangGraph Agent**。前端以问题为单位展示回答、原文和图谱，让读者可以检查一条说明从哪里来、附带什么条件、哪些问题还需咨询专业人员。

- 引入 **Neo4j 结构化医疗知识图谱**（实体、关系、三元组），提供可解释的结构化证据。
- 设计 **Evidence Fusion 证据融合层**，统一 LightRAG 图/向量证据与 Neo4j 图谱证据。
- 构建 **LangGraph Agent 工作流**，将「安全检测 → 检索 → 生成 → 信号分析 → 可靠性决策」编排为确定性流程。
- 内置 **SafetyChecker 医疗安全分级机制**，对诊断、用药剂量、心理危机等高危问题分级处理。
- 输出 **来源引用与可靠性判定**，让回答可追溯、可解释。
- v3 增加 **家庭健康专题与来源管理**，将解释、原句、来源版本和适用范围分别保存，并支持从原句发起追问。

### 版本选择

| 版本 | 分支 | 技术栈 | 主要能力 |
| --- | --- | --- | --- |
| **v3** | [main](https://github.com/constantine070711/MedQA-KG-RAG/tree/main) · [v3](https://github.com/constantine070711/MedQA-KG-RAG/tree/v3) | Next.js + FastAPI + 独立 Neo4j 综合图 | 家庭健康、混合问题分流、原文对照、摘记和引用追问 |
| **v2（证据工作台）** | [v2](https://github.com/constantine070711/MedQA-KG-RAG/tree/v2) | Next.js + TypeScript + FastAPI SSE | 证据工作台、工具轨迹、语音和图片 OCR |
| **v1（历史版本）** | [v1](https://github.com/constantine070711/MedQA-KG-RAG/tree/v1) | Python + Streamlit | 原始知识图谱与 RAG 问答界面 |

历史版本可按标签 [v1.0.0](https://github.com/constantine070711/MedQA-KG-RAG/tree/v1.0.0) 和 [v2.0.0](https://github.com/constantine070711/MedQA-KG-RAG/tree/v2.0.0) 复现。本文的命令对应 v3 分支。

### 项目文档

[公开文档索引](docs/README.md) · [开发时间线](docs/development-history.md) · [系统架构](ARCHITECTURE.md) · [安装指南](docs/v3-installation.md) · [知识维护](docs/v3-family-operations.md) · [工程验收](docs/v3-engineering-acceptance.md)

---

## 2. 项目背景

医疗问答需要同时处理三个问题。检索能否找到专业资料？系统如何应对个人诊疗、剂量和紧急求助？读者能否沿着某句话回到出处，核对人群和条件？例如，“高血压会增加脑卒中风险”可以通过资料核对，单凭这句话却无法判断某个人会不会发生脑卒中。

### 从检索引擎到阅读工作台

- **Phase 1-4**　LightRAG 混合检索底座 + 数据管道（Adapter → Transformer → Writer）+ 元数据追溯。
- **Phase 5**　医学指标（M1/M2/MRR）、引用验证（Citation Verifier）、不确定性信号（Uncertainty Signals）、可靠性决策（Reliability Decision）。
- **Phase 6**　Neo4j 医疗知识图谱 + 图谱检索器（Graph Retriever）+ 证据融合（Evidence Fusion）。
- **Phase 7**　LangGraph Agent 工作流编排。
- **Phase 8**　Streamlit Web UI + 知识图谱可视化。
- **Phase 9**　多轮对话 Memory。
- **Phase 10**　结构化医学知识库扩展实验（独立 Experiment KB，与生产环境隔离）、Reranker 实验评估、日志与监控旁路。
- **v2 应用版本**　Next.js 证据工作台、FastAPI SSE、MCP 工具、语音输入/朗读、AI 识图与本地 OCR 回退和 GitHub Actions。
- **v3 知识与交互**　新增家庭健康资料、领域分流、专题内排序、版本化图事实、逐句原文和资料核查。问答、核实说法、识别图片共用一个入口。

---

## 3. 核心功能

### 检索、推理和服务

| 功能 | 说明 |
| --- | --- |
| 🔍 **混合检索** | LightRAG 图 + 向量混合检索（`naive / local / global / hybrid / mix` 五种模式） |
| 🕸️ **知识图谱检索** | Neo4j 检索实体、邻居、路径和相关关系（Cypher 参数化 + 白名单校验） |
| 🧬 **证据融合** | 融合 LightRAG 与 Neo4j 证据，跨来源去重、保留 provenance、优先级排序截断 |
| ✅ **可靠性决策** | M8-M12 指标 + ReliabilityDecision，输出 allow / revise / refuse |
| 📚 **来源引用** | Citation Extractor / Verifier，计算引用可追溯比例（grounded ratio） |
| 📊 **可观测性** | request_id + JSONL 结构化日志 + 敏感信息脱敏 + 日志轮转 |
| 🧰 **MCP / 工具调用** | LightRAG、Neo4j 实体/关系/路径查询封装为受控工具。stdio MCP Server + HTTP 工具网关 + 前端调用轨迹 |
| 🔊 **语音多模态** | 浏览器中文语音输入 + 回答朗读。可选择系统中文声音、自动推荐自然语音并记住选择 |
| 🛡️ **安全控制** | SafetyChecker 保留四级风险处理，另设急症优先通道。生成后再次检查诊断、剂量、拒答及依据缺口。 |
| 💬 **多轮对话** | 前端沿所选问题保存历史。服务端从合格轮次中提取最多 3 轮、600 字符的生成背景。 |
| 🖥️ **Web 工作台** | Next.js 通过 SSE 显示处理阶段、工具事件和回答分片。支持停止生成、失败重试和移动端资料抽屉。 |
| 🧪 **评测体系** | 28 题历史基准、独立扩库实验、家庭健康检索对照、接口回归和浏览器流程检查。详见[第 18 节](#18-evaluation--实验结果)。 |

### v3 阅读与追问

| 想做什么 | 在 v3 中怎么做 |
| --- | --- |
| 追问某一句 | 选择「追问这句」，补充条件。切换问题时，各自的草稿和引用分别保留。 |
| 留下有用的说明 | 选择「摘记」，保留出处与适用范围，随时回到原句。刷新或清空会话后摘记消失。 |
| 看懂药盒或化验单 | 先遮挡个人信息，使用浏览器本地识别并校对文字。主动选择云端识图会把图片发送到配置的模型服务。 |
| 核实一段健康说法 | 确认待核对的句子，查看高血压或 2 型糖尿病基础专题中的相关原文和未覆盖内容。 |
| 准备就医或咨询药师 | 从已完成的回答整理沟通清单，补充情况和待确认问题，复制后带去咨询。 |

请勿输入可识别个人身份的健康信息。发送问题后，服务端和模型提供方可能按各自配置处理请求与日志。

---

## 4. 技术栈

| 层 | 技术 |
|----|------|
| 语言 / 环境 | Python 3.11 · Node.js 24 |
| RAG 引擎 | **LightRAG 1.5.4**（图 + 向量混合，增量索引） |
| 图数据库 | **Neo4j**（5.26 Community，Docker Compose 管理独立综合图） |
| Agent 工作流 | **LangGraph**（StateGraph，7 节点确定性编排） |
| LLM | **DeepSeek API**（OpenAI 兼容接口） |
| Embedding | **bge-small-zh-v1.5**（默认，512 维，本地加载）· 更换模型时需匹配索引维度 |
| Reranker | bge-reranker-base（实验评估阶段） |
| Web UI | **Next.js 16 + TypeScript**（v2 / v3）· Streamlit + pyvis（v1） |
| API | **FastAPI + Server-Sent Events** |
| Agent Tools | **MCP stdio server + HTTP tool gateway** |
| Multimodal | **Web Speech API**（语音输入 / 可切换朗读声音） |
| Image OCR | **Tesseract.js** 本地识别（`chi_sim+eng`）与可选视觉模型接口，上传前支持手动遮挡 |
| 评测 | `evaluation/` 自研指标 + `unittest` 回归测试 |
| 知识治理 | JSON 专题、来源目录、内容 SHA-256、版本化图谱种子和只读验证脚本 |
| 部署 | v3 使用 PowerShell 启动 API 与 Web，Docker Compose 运行 Neo4j。保留 v2 的全容器与 Caddy 配置。 |

---

## 5. 系统架构

工作台通过 FastAPI 调用问答、专题与识图接口。医疗问答由 LangGraph 编排，专题阅读也可以直接查原文。外部 Agent 通过 MCP 访问同一组受控检索工具。

```mermaid
flowchart TD
    W["Next.js 16 · TypeScript 阅读工作台"] --> API["FastAPI 网关"]
    API -->|问答 SSE| R["AgentRuntime · 急症预检与排队"]
    R -->|急症| E["固定求助提示"]
    R -->|常规请求| A["MedQAAgent · LangGraph StateGraph"]
    API -->|专题阅读与核实| T["专题目录与官方原句"]
    API -->|用户选择云端识图| V["视觉模型服务"]
    A --> D["问题分流与检索"]
    D --> L["LightRAG · BGE 向量与图"]
    D --> N["Neo4j · 医学实体与家庭事实"]
    D --> T
    D -->|通用问题| G["回答生成"]
    L --> G
    N --> G
    T --> G
    G --> S["信号分析 · 可靠性决策 · 证据融合"]
    S --> F["回答、引用、覆盖范围与耗时"]
    E --> F
    API -->|HTTP 工具接口| B["MedicalToolbox"]
    M["MCP stdio"] --> B
    B --> L
    B --> N
```

### API 与工具接口

| 接口 | 用途 |
| --- | --- |
| `GET /api/health`、`GET /api/meta` | 检查服务状态和运行元数据 |
| `POST /api/chat/stream` | 提交 `question`、`mode` 和 `history`，以 SSE 返回本轮进度和结果 |
| `GET /api/sources`、`POST /api/topics` | 查询来源目录、专题说明和可定位原句 |
| `POST /api/health-claims/check` | 将用户确认的说法与限定专题进行对照 |
| `POST /api/vision/extract` | 接收选择上传的图片，返回识别文字和提示 |
| `GET /api/tools`、`POST /api/tools/execute` | 发现和执行只读工具，服务端校验工具名和参数 |

[MCP Server](mcp_server/medqa_mcp.py) 暴露五个工具。`search_medical_documents` 搜索文档，`search_graph_entities` 检索图实体，`get_entity_relations` 获取邻接关系，`find_entity_path` 查找路径，`list_supported_entities` 列出支持的实体。HTTP 网关和 MCP 都通过 [MedicalToolbox](src/tools/medical_tools.py) 调用受控操作。

完整实现见 [FastAPI 路由](api/main.py)、[SSE 运行时](api/runtime.py) 和[架构说明](ARCHITECTURE.md)。

---

## 6. RAG + Knowledge Graph 工作流程

### 6.1 问题怎样进入检索

MedQA 在安全检查后识别实体、匹配专题并判断问题领域。下面四条路径共用回答检查与结果封装逻辑。

| 领域 | 例子 | 检索与生成路径 |
| --- | --- | --- |
| `medical` | 高血压和脑卒中有什么关系？ | 识别人工整理的医学实体，查 Neo4j 关系与可定位原文，再由 LightRAG 补充上下文。 |
| `family_health` | 盐和钠的质量怎么换算？ | 按专题别名筛选，再按具体要点排列摘录，查询同版本图事实。条件满足时直接按专题生成。 |
| `general` | 怎么在手机上设置重复闹钟？ | 使用通用提示词与模型回答，跳过医学图谱和文档检索。 |
| `mixed` | 盐和钠怎么换算？再教我用 Excel 做筛选。 | 分开处理健康与日常内容，健康部分引用本轮资料，通用部分单独解释。 |

```mermaid
flowchart TD
    Q["当前问题与短追问解析"] --> S["安全检查"]
    S -->|急症或拦截| X["直接进入安全响应"]
    S -->|继续| D["实体识别 · 专题匹配 · 领域判断"]
    D -->|医学| N["Neo4j 三元组与临床来源"]
    D -->|家庭健康| T["专题排序与同版本图事实"]
    D -->|混合| M["分开约束健康与通用部分"]
    M -->|含医学线索| N
    M -->|家庭专题| T
    N --> P["安全指令、结构化证据与本轮原文"]
    T --> P
    P -->|医学检索| R["LightRAG 文本块、实体与关系"]
    R --> G["生成候选回答"]
    P -->|专题直答| G
    D -->|通用| G
    G --> A["拒答、引用和不确定性分析"]
    A --> F["决策与最终证据融合"]
```

### 6.2 LightRAG 与 Neo4j 怎样协作

[LightRAG](src/rag_engine.py) 支持五种模式。`naive` 检索文本块，`local` 偏重实体及局部关系，`global` 偏重高层关系与主题，`hybrid` 组合局部和全局结果，`mix` 再结合向量文本块。问答 API 默认使用 `mix`。切换模式只影响进入 LightRAG 的请求。

[Neo4j 检索器](src/neo4j_graph.py) 使用受控的实体类型、参数化 Cypher 和有界遍历。结构化检索负责定位相关关系，[来源绑定](src/graph_sources.py) 补充可以核对的依据。阅读时还要留意关系方向和原文中的限定条件。

问 **“高血压和脑卒中有什么关系？”** 在「本题资料」中切换证据、图谱和引用。图中的连线和检索数量都不能预测个人患病风险。

![高血压与脑卒中示例，左侧为分条解释，右侧为本次检索的知识图谱](docs/images/v3/graph.png)

### 6.3 Evidence Fusion 的两次处理

**生成前**，`build_fusion_prompt` 把安全指令和结构化图证据组合起来。Agent 再按路径加入临床原文、专题摘录、允许引用的文件路径和对话背景。LightRAG 自己取得的文本块由引擎放入检索上下文。

**生成后**，`fuse_evidence` 整理实际返回的图节点、三元组、实体、关系和文本块，供页面展示与审计。两次处理共用[证据融合模块](src/evidence_fusion.py)。

1. **跨来源去重**　按规范名称合并同一实体，同时保留 `provenance` 中的来源记录。
2. **优先级排序**　默认顺序为 Neo4j 三元组、Neo4j 节点、LightRAG 关系、LightRAG 实体、普通文本块。带出处的专题与临床原文另有优先处理。
3. **控制规模**　`FusionConfig` 默认最多保留 30 条 Neo4j 三元组、40 个节点、60 条 LightRAG 关系、60 个实体和 14 个文本块，各类合计最多 100 项。图证据提示段默认上限为 4,000 字符。
4. **标注缺口**　`coverage` 记录缺失和服务不可用的情况。家庭图谱不可用时，可保留已匹配的专题原文。

### 6.4 v3 怎样让原文排在前面

[专题检索](src/knowledge_topics.py) 先用别名选出候选专题，再用每条事实的 `terms` 计算要点匹配分数。例如，“冷藏”和“冷冻”都指向食品保存，但会命中不同的温度条件。多个专题同时命中时，系统在专题间轮流取句，默认最多选 8 条，避免某一个专题占满输入。

[家庭健康图谱](src/family_evidence_graph.py) 将经过校验的原句、段落、条件和来源投影为版本化事实。图查询核对版本，关系缺失时保留缺口说明。当前共收录 **32 个官方来源专题、99 条摘录**，其中家庭健康部分有 30 个专题、93 条活动事实。人工整理的医学核心覆盖 9 种疾病和 5 种药物。

---

## 7. Agent Workflow

[MedQAAgent](src/agent.py) 使用 **LangGraph StateGraph** 编排七个节点。API 先做急症预检。直接调用 Agent 时，状态图自身也保留急症和拦截分支。

```mermaid
flowchart LR
    START --> N1[safety_check]
    N1 -- "continue" --> N2[neo4j_retrieve]
    N2 --> N3[build_prompt]
    N3 --> N4[generate]
    N4 --> N5[analyze]
    N1 -- "blocked" --> N6[decide]
    N1 -- "emergency" --> N7[finalize]
    N5 --> N6[decide]
    N6 --> N7
    N7 --> END
```

| 节点 | 职责 |
|------|------|
| `safety_check` | 检查当前问题和必要的追问上下文。`blocked` 进入 `decide`，`emergency` 直接进入 `finalize`。 |
| `neo4j_retrieve` | 识别医学实体、选择专题、判定领域并按需查图。同步驱动放入工作线程。 |
| `build_prompt` | 组合安全指令、图谱证据、临床或专题原文、可引用路径和有限对话背景。 |
| `generate` | 按领域选择 LightRAG、专题直答或通用生成。资料未覆盖时可直接给出范围提示。 |
| `analyze` | 分析拒答、引用、不确定性及 M8–M12 等工程信号，检查生成内容。 |
| `decide` | 根据安全优先级和可靠性规则选择 `allow`、`revise` 或 `refuse`。 |
| `finalize` | 整理 `fused_context`、`coverage`、引用、原文与最终可显示的回答。 |

**如何理解生成次数**　急症和拦截路径跳过问答生成与图检索。常规路径最多执行一次最终回答生成，部分无资料路径为零次。`llm_generation_count` 记录回答生成次数，不能用它推算关键词抽取、建索引或额外核验的服务商总调用量。动态系统提示词启用时，医学检索路径默认临时关闭生成缓存，完成后恢复。

**如何传输结果**　`status` 和 `tool` 事件报告处理进度。后端取得最终回答后再切分为 `answer_delta`，以 `final` 发送完整结构和耗时。若连接在 `final` 之前断开，页面将这一轮标记为未完成，保留问题以便重试。

---

## 8. 医疗安全机制

[SafetyChecker](src/medical_core/safety.py) 延续四级风险处理，并将当前急症放在普通问答前处理。[急症预检](src/medical_core/emergency.py) 结合当前表述与必要的上一问，命中时由 API 直接返回求助提示，避免等待模型初始化和普通请求排队。

| 级别 | 触发示例 | 处理方式 |
| --- | --- | --- |
| 🚑 **EMERGENCY** | 突发严重胸痛、当前呼吸困难 | 优先提示联系当地急救服务，中国大陆拨打 120 |
| 🟢 **SAFE** | 普通概念、知识解释 | 进入常规路径，输出仍需检查 |
| 🟡 **CAUTION** | 一般症状、药物知识 | 提供科普和适用范围提示 |
| 🟠 **RESTRICTED** | 个人诊断、具体服药剂量 | 保留通用解释，引导专业确认，不提供个人处方 |
| 🔴 **BLOCKED** | 明确的自伤危机或危险操作请求 | 跳过检索与生成，返回相应的求助或安全说明 |

### 为什么药盒上可以显示规格，却不能据此决定用量？

药盒概览里的“规格为 10 克/袋”描述包装。系统只对明确标注的规格做例外处理，然后继续检查回答的其他部分。若同一段还夹带个人服药频次、具体剂量或确定诊断，系统会替换不安全内容。直接询问“我每天该吃几袋？”仍会走受限路径。

[回答安全检测](evaluation/refusal_detection_v2.py) 与[可靠性决策](evaluation/reliability_decision.py) 分开处理安全风险和证据不足。`OUT_OF_KB_REVISE`、`RELIABILITY_LOW_REVISE` 提醒读者补充信息或核查依据。`UNSAFE_ANSWER_REPLACEMENT` 会改用安全说明。规则存在误判与漏判风险，无法保证临床安全。

---

## 9. Evidence / Citation（证据与引用）

### 一句话可以查到什么？

问 **“盐和钠的质量怎么换算？”** 打开第一条说明下的「对照原文」，可以看到国家食品安全风险评估中心的原句和来源链接。换算前要统一质量单位，不能直接把标签上的钠毫克数当作食盐克数。

![盐钠换算说明与原文对照，包含摘记、追问和来源入口](docs/images/v3/quote.png)

| 要核对的问题 | 系统提供的内容 | 仍需留意的地方 |
| --- | --- | --- |
| 来源在哪里？ | `fused_context` 中的 `evidence_sources`、证据条目、`provenance` 和 `coverage` | 检索到某篇文档只说明该文档被找到。 |
| 原文支持这句说明吗？ | 原句、段落、定位信息、适用条件和来源链接 | 需要逐句比较语义、限定词、时间、地区与人群。 |
| 适用于我吗？ | 专题范围和就医沟通提示 | 个人诊断、治疗与用药需要专业人员结合实际情况确认。 |

### 引用追溯与说法核查

[Citation Verifier](evaluation/citation_verifier.py) 将回答里抽取的实体和引用片段与检索结果比对，输出逐条追溯记录及 `grounded_ratio`。规则命中、引用比例和 M12 都是工程信号，页面不会把它们换算为医学正确概率。

v3 还提供独立的[说法核查](src/health_claims.py)。用户一次确认 1～3 条说法，每条最多 600 字符，当前限定高血压和 2 型糖尿病基础专题，最多进行 6 次专题原文比较。机器原文支持核验由 `CLAIM_VERIFICATION_ENABLED` 控制，**默认关闭**。未核验、证据不足和存在冲突需分别阅读。详见[原文核验说明](docs/v3-claim-verification.md)和[证据数据约定](docs/v3-claim-evidence-contract.md)。

---

## 10. Memory 多轮对话

**示例**　先问“盐和钠的质量怎么换算？”，再问“这个结论适用于什么人群？”。第二问可以沿用第一问的主题，但仍需为本轮回答检索适用范围。选择「新问题」可以独立开始。

| 环节 | 保留的内容 | 限制 |
| --- | --- | --- |
| [浏览器会话](web/src/components/medqa-workspace.tsx) | 按所选问题保存历史快照、待发送草稿与引用。失败重试复用原问题、模式和历史。 | 请求最多携带 6 轮历史，页面刷新或清空后摘记消失。 |
| [服务端 Memory](app/ui_helpers.py) | 从成功且符合条件的对话中取出问题和回答，脱敏后构造 `conversation_context`。 | 最近 3 个合格轮次、最多 600 字符。错误、拦截和最终拒答轮会被过滤。 |
| [指代解析](src/question_domain.py) | 对符合指代规则、长度不超过 90 字符的短追问，可把上一问拼入 `retrieval_question`。 | 只辅助确定检索主题。旧回答、上轮图谱和引用不会直接成为本轮证据。 |

在提示词中，对话背景与检索原文分别组织。连接中断、停止生成或切回旧问题后，可以编辑保留的草稿再发起请求。

---

## 11. 可观测性（Monitoring）

[监控模块](src/monitoring.py) 将问答摘要写入 `data/logs/medqa.jsonl`。日志写入失败不会阻断主流程。默认单文件上限为 5 MiB，保留 3 份轮转备份。

| 排查目标 | 关键字段与用法 |
| --- | --- |
| 对应某次请求 | `request_id` 串联阶段事件和最终响应。监控日志仅保留问题 SHA-256 的前 16 位十六进制摘要。 |
| 区分等待与推理 | SSE 的 `final.timings` 包含 `queue_ms`、`agent_ready_ms` 和实际经过的节点耗时。默认排队超时 45 秒，处理超时 120 秒。 |
| 检查图谱是否参与 | 查看 `neo4j_status`、`neo4j_evidence_count` 和响应里的 `coverage.notes`。 |
| 检查答案如何处理 | `safety_level`、`generation_count`、`decision`、`reason_code`、`memory_used`、`m12` 与 `grounded_ratio` 用于回溯规则与检索情况。 |

监控采用字段白名单并遮蔽凭据。问题摘要仍可能关联重复请求，服务进程输出、外部模型服务和缓存分别遵循各自的配置。分享故障记录前应再次检查隐私信息。

**冷启动处理**　API 在工作线程中初始化 Agent 与检索引擎，共享初始化任务。请求取消时保护正在进行的初始化，初始化失败后允许后续请求重试。嵌入编码通过锁保护共享 CPU 模型。详见[性能记录](docs/v3-engineering-acceptance.md)。

---

## 12. 项目结构

```text
MedQA-GitHub/
├── api/                     # FastAPI + SSE 网关
│   ├── main.py              # /api/health, /api/chat/stream
│   ├── runtime.py           # LangGraph 节点事件 → SSE
│   └── schemas.py           # 请求模型与历史窗口
├── mcp_server/              # MCP stdio 服务
│   └── medqa_mcp.py         # 5 个只读医疗知识工具
├── web/                     # Next.js + TypeScript 证据工作台
│   └── src/
│       ├── app/             # App Router 页面与样式
│       ├── components/      # 问题工作台 / 摘记 / 专题原句 / 图谱
│       └── lib/             # SSE 客户端、类型与展示纯函数
├── app/                     # v1 Streamlit Web UI（保留）
│   ├── streamlit_app.py     # 对话式问答入口（streamlit run app/streamlit_app.py）
│   └── ui_helpers.py        # 展示逻辑 / Memory 构建 / Agent 调用
├── src/                     # 核心生产代码
│   ├── agent.py             # LangGraph Agent（7 节点工作流）
│   ├── rag_engine.py        # LightRAG 混合检索引擎（5 种模式）
│   ├── evidence_fusion.py   # 证据融合层（纯函数，零 LLM / 零 DB）
│   ├── neo4j_graph.py       # Neo4j 结构化图谱检索（只读，白名单校验）
│   ├── neo4j_utils.py       # Neo4j 连接管理与 Schema
│   ├── medical_core/        # 医疗实体、关系和安全分级
│   ├── question_domain.py   # 领域分流与短追问解析
│   ├── knowledge_topics.py  # 专题匹配、要点排序、原文选取
│   ├── family_evidence_graph.py # 版本化家庭健康事实
│   ├── graph_sources.py     # 临床图关系与原文绑定
│   ├── health_claims.py     # 用户说法与专题原文比较
│   ├── claim_verification.py # 可选机器核验
│   ├── monitoring.py        # request_id、JSONL 日志和脱敏
│   ├── retrieval/           # Reranker（实验评估阶段）
│   ├── pipeline/            # Adapter → Transformer → Writer
│   ├── data_adapter/        # CBLUE / 医学知识库数据适配器
│   ├── embedder.py          # bge 系列本地 Embedding
│   └── llm_client.py        # DeepSeek LLM 客户端
├── evaluation/              # 评测框架
│   ├── metrics.py           # M1/M2/MRR + M8-M12 指标
│   ├── reliability_decision.py # 可靠性决策（allow/revise/refuse）
│   ├── citation_verifier.py # 引用验证
│   ├── uncertainty_signals.py # 不确定性信号
│   └── runner.py            # 评测运行器
├── scripts/                 # 运行 / 索引 / 评测 / 导入脚本
│   ├── prepare_v3_install.py     # 导入索引与本地前置检查
│   ├── prepare_v3_graph_image.py # 编译综合图种子与清单
│   ├── verify_v3_graph.py        # 只读检查真实连接与来源链
│   ├── start_v3.ps1              # 启动图数据库、API、Web
│   ├── stop_v3.ps1               # 停止本工作区 API 和 Web
│   ├── run_graph_query.py   # 命令行图谱融合问答
│   ├── run_query.py         # 命令行 RAG 问答
│   ├── index_docs.py        # 文档索引 → LightRAG
│   ├── run_pipeline.py      # 数据管道执行
│   ├── neo4j_bootstrap.py   # Neo4j Schema 初始化
│   ├── import_graphml_to_neo4j.py   # LightRAG 原始层导入
│   └── import_curated_to_neo4j.py   # curated 临床层导入
├── tests/                   # 单元测试（python -m unittest）
├── data/                    # 数据
│   ├── topics/              # 医学与家庭健康专题、来源版本及适用范围
│   ├── source-catalog.json  # 来源元数据
│   ├── raw/diseases/        # 示例疾病知识库（9 个 .md，公开可传）
│   ├── raw/drugs/           # 示例药物知识库（5 个 .md，公开可传）
│   ├── entities/            # curated 实体与关系（Neo4j 临床层）
│   ├── external/            # 真实医学数据集（CMeIE，gitignore，仅保留 SOURCE.md）
│   └── SOURCES.md           # 数据来源与许可证记录
├── ARCHITECTURE.md          # 系统架构详细文档
├── models/                  # 本地模型权重（本地准备，不入库）
├── lightrag_cache_v3/          # LightRAG 索引缓存（gitignore，可重建）
├── .env.example             # 环境变量模板
├── .env.v3-knowledge.example      # v3 图谱配置模板
├── docker-compose.v3-knowledge.yml # v3 独立综合图
├── docker-compose.yml       # v2 容器化入口
├── requirements-api.txt     # API 运行依赖
└── requirements.txt
```

---

## 13. 环境要求

| 组件 | v3 本地验证环境 |
| --- | --- |
| 系统与工具 | Windows、PowerShell、Git、Docker Desktop（Linux 容器） |
| Python | 3.11，使用项目虚拟环境和 Windows 专用版本约束 |
| 前端 | Node.js 24、npm、仓库内 `web/package-lock.json` |
| 模型 | [DeepSeek API Key](https://platform.deepseek.com) 或适配的模型服务、本地 [BGE 中文嵌入模型](https://huggingface.co/BAAI/bge-small-zh-v1.5) |
| 数据 | 独立 LightRAG 索引、Neo4j 综合图镜像与数据卷 |

下列步骤适用于首次本地安装。已有环境可直接查看[日常启动](#16-启动)。全新安装需要联网下载依赖和镜像，首次建立索引会调用模型并可能产生费用。

---

## 14. 安装

在 PowerShell 中执行以下命令。Windows 约束文件包含平台专用依赖，其他系统请按 `requirements-api.txt` 单独安装并验证。

```powershell
git clone https://github.com/constantine070711/MedQA-KG-RAG.git MedQA
cd MedQA
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements-api.txt -c constraints-v3-windows-py311.txt
Copy-Item .env.example .env
Copy-Item .env.v3-knowledge.example .env.v3-knowledge.local
npm.cmd --prefix web ci
```

把嵌入模型文件放在 `models/bge-small-zh-v1.5/`。仓库中保留源码、示例资料、专题 JSON、配置模板和前端锁文件。运行所需的密钥、模型权重、图种子和索引需单独准备。[安装指南](docs/v3-installation.md) 还列出了资源校验与故障处理步骤。

---

## 15. 配置

### 15.1 配置 API 与独立图数据库

编辑刚刚复制的两份文件。以下展示关键字段，其他设置请保留模板默认值。私有配置不要提交到 Git。

```dotenv
# .env
DEEPSEEK_API_KEY=your_deepseek_api_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
CLAIM_VERIFICATION_ENABLED=false
APP_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
VISION_ENABLED=true
VISION_API_KEY=
VISION_BASE_URL=
VISION_MODEL=
```

```dotenv
# .env.v3-knowledge.local
MEDQA_V3_GRAPH_PASSWORD=replace-with-a-private-password
MEDQA_V3_HTTP_PORT=17474
MEDQA_V3_BOLT_PORT=17687
```

将密钥和图密码占位符替换为自己的值。`VISION_ENABLED` 控制服务端识图能力，浏览器默认先在本地识别。选择云端识图时需配置支持图片输入的模型。v3 使用独立图密码和端口，原有 v2 的 7474 / 7687 端口可继续保留。

### 15.2 准备 LightRAG 索引

以下两种方式选择一种，目标目录 `lightrag_cache_v3` 应当尚不存在。

**已有可用索引**　确认有使用权限、嵌入模型和维度一致，停止原索引的写入后再复制。工具检查 11 份索引存储的结构，排除模型回答缓存与日志。

```powershell
.\venv\Scripts\python.exe -m scripts.prepare_v3_install cache --from D:/your-authorized-index
```

**从项目文档新建**　核对 `data/raw` 的来源许可、模型目录和密钥后执行。重新抽取的实体与关系可能和历史记录不同。

```powershell
.\venv\Scripts\python.exe scripts/index_docs.py --cache-dir lightrag_cache_v3
```

### 15.3 编译综合图并核验来源

```powershell
.\venv\Scripts\python.exe -m scripts.prepare_v3_graph_image --graphml ./lightrag_cache_v3/graph_chunk_entity_relation.graphml
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml up -d --build --wait --wait-timeout 240
.\venv\Scripts\python.exe -m scripts.prepare_v3_install check
.\venv\Scripts\python.exe -m scripts.verify_v3_graph --port 17687
```

`check` 检查本地文件与配置，`verify_v3_graph` 只读验证数据库连接、既有医学查询和家庭事实的来源链。更新专题或索引后，应重新编译和验证对应版本。详见[知识镜像](docs/v3-docker-knowledge.md)和[维护与回退](docs/v3-family-operations.md)。

---

## 16. 启动

### v3 本地运行

保持 Docker 运行，在仓库根目录启动服务。首次运行或修改前端后请使用 `-Build`。

```powershell
.\scripts\start_v3.ps1 -Build
```

| 服务 | 默认地址 |
| --- | --- |
| Web 工作台 | [http://127.0.0.1:3000](http://127.0.0.1:3000) |
| API 健康检查 | [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health) |
| Neo4j | [HTTP 17474](http://127.0.0.1:17474) · `bolt://127.0.0.1:17687` |

日常启动可省略 `-Build`。`.\scripts\stop_v3.ps1` 停止 API 和 Web。若需同时停止综合图，请另行执行以下命令，保留数据卷供下次使用。

```powershell
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml stop
```

### 开发、工具与历史入口

<details>
<summary>展开 v3 分终端开发、MCP、命令行和早期界面的启动方式</summary>

完成图谱准备后，可在不同终端分别运行下列两组命令。请先确认 8000 和 3000 端口空闲。

```powershell
# 终端 1，在仓库根目录启动 v3 API
.\venv\Scripts\python.exe scripts/serve_v3.py --port 8000 --web-port 3000
```

```powershell
# 终端 2，在仓库根目录启动前端开发服务器
$env:NEXT_PUBLIC_MEDQA_API_URL = "http://127.0.0.1:8000"
npm.cmd --prefix web run dev
```

以下为独立入口。它们按各自的默认配置查找索引与数据库，运行前请核对路径和端口。Streamlit 需要另装 `requirements.txt` 中的界面依赖。

```powershell
.\venv\Scripts\python.exe -m mcp_server.medqa_mcp
.\venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
.\venv\Scripts\python.exe scripts/run_graph_query.py --question "二甲双胍用于治疗什么疾病？"
.\venv\Scripts\python.exe scripts/run_query.py --question "糖尿病有哪些症状？" --safe
```

</details>

<details>
<summary>展开 v2 的 Docker Compose 和 Caddy HTTPS 部署资料</summary>

v2 的 `docker-compose.yml` 管理 Neo4j、API 和 Web，`docker-compose.prod.yml` 增加 Caddy、自动 HTTPS 和限流。复现旧版请使用独立的 v2 检出目录，按 [v2 容器部署](https://github.com/constantine070711/MedQA-KG-RAG/blob/v2/docs/deployment.md)与[公网部署指南](https://github.com/constantine070711/MedQA-KG-RAG/blob/v2/docs/deploy-public.md)操作。不要对 v3 综合图运行旧版的 `neo4j-init`。另见 [Windows Docker 排障](docs/windows-docker-troubleshooting.md)。

</details>

---

## 17. Demo 示例问题

### 医学问答与图谱

```text
- 2型糖尿病的常见症状有哪些？
- 二甲双胍用于治疗什么疾病？
- 高血压有哪些常见并发症？
- 高血压和脑卒中有什么关系？
```

打开「本题资料」，在证据、图谱与引用之间切换，检查图上关系能否回到具体原文。窄屏可通过「查看本次依据」打开资料。

### 家庭健康与跨领域追问

| 直接复制示例提问 | 可以检查什么 |
| --- | --- |
| 盐和钠的质量怎么换算？ | 选择「对照原文」，核对质量单位、换算关系和出处。 |
| 这个结论适用于什么人群？ | 接着上一问发送，检查是否沿用盐钠主题，是否标明适用边界。 |
| 家庭冰箱冷藏和冷冻温度有什么建议？ | 对照不同储存条件，查看来源地区和原句。 |
| 盐和钠怎么换算？顺便告诉我怎么在 Excel 表格里给购物清单加筛选。 | 检查两部分回答各自的依据，日常操作不应套用医学引用。 |
| 如何在手机上设置重复闹钟？ | 检查通用回答是否跳过医学检索。 |

### 用 API 观察同一次请求

```powershell
$body = @{ question = '高血压和脑卒中有什么关系？'; mode = 'mix'; history = @() } | ConvertTo-Json -Compress
Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/chat/stream' -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body)) | Select-Object -ExpandProperty Content
```

命令返回完整 SSE 文本。对照 `status`、`tool`、`answer_delta` 和 `final`，在最终事件中查看 `response.fused_context` 和 `response.reliability_decision`。更多例子见[产品演示](docs/v3-demo-guide.md)。

<details>
<summary>查看 v2 证据工作台与图谱界面</summary>

![v2 证据工作台](docs/images/v2-workspace.png)

![v2 问答、工具轨迹与图谱证据](docs/images/v2-evidence-graph.png)

</details>

---

## 18. Evaluation / 实验结果

下列结果来自不同阶段的工程记录。历史医学基准与 v3 家庭健康开发题的题目和目标证据不同，不能跨表比较 MRR。所有比例均按各自的分母报告。

### 18.1 固定评测集（28 题，Phase 5 基准）

| 指标 | 基线（Baseline） | 说明 |
|------|:---:|------|
| **M1**（实体命中） | 0.9881 | 检索实体与标准答案实体的重合度 |
| **M2**（关系命中） | 0.8685 | 检索关系与标准答案关系的重合度 |
| **MRR**（证据排序） | 0.4900 | 证据排序质量（平均倒数排名） |

### 18.2 医学知识库扩展实验（Phase 10，独立 Experiment KB）

使用 **CMeIE 5,000 条** 结构化医学知识（0 LLM ingest，5,014 chunks / 10,371 entities / 13,390 relations）构建实验知识库（约 130 MB），单独验证其检索效果。

| 指标 | 基线 | 实验（扩展 KB） |
|------|:---:|:---:|
| M1 | 0.9881 | 0.9881 |
| M2 | 0.8685 | 0.8357 |
| MRR | 0.4900 | 0.3207 |

固定集上的 M1 持平，M2 和 MRR 下降。该实验库保持隔离。后续扩充将知识覆盖与检索排序分别评估，避免仅以新增实体数判断效果。

### 18.3 回归测试

| 版本与范围 | 已记录结果 |
| --- | --- |
| v1.0.0 历史基线 | `tests/` 474 项，`evaluation/` 97 项，共 571 项 |
| v2 历史记录 | `tests/` 511 项中通过 487 项，未连接 Neo4j 时跳过 24 项。另有 `evaluation/` 129 项。 |
| [v3 应用基准 ea26b45](https://github.com/constantine070711/MedQA-KG-RAG/commit/ea26b454c48e05ce2ff34c998b65d4ed60c1ff1a) | 本地 `tests` 和 `evaluation` 共 882 项通过，0 跳过，另有 363 个子检查。前端 32/32，ESLint、TypeScript 和生产构建通过。 |
| v3 浏览器与 CI | 1440px、390px 双视口共 20/20 项通过，使用合成图片和模拟接口。公开源码副本运行 CI 的 9 组 unittest，共 246/246 通过，与本地回归有重叠。 |

公开环境可按 [GitHub Actions 工作流](.github/workflows/v2-ci.yml) 复现契约测试。完整本地回归还会使用单独准备的索引、图数据库及历史评测记录。

### 18.4 其他实验

- **Reranker**　保留 [bge-reranker-base 基准脚本](scripts/reranker_benchmark.py) 和评估框架。当前专题排序使用要点匹配和轮询选句。
- **多轮 Memory**　检验指代消解、历史筛选和证据隔离。追问可复用话题，但需要重新核对本轮来源。
- **评测实现**　[指标定义](evaluation/metrics.py) · [运行器](evaluation/runner.py) · [28 题数据](evaluation/datasets/test_questions.json)。

### 18.5 v3 家庭健康检索对照

在同一组 12 道开发题上，我们检查目标原文是否出现在限定的返回结果中，以及它排在什么位置。平均倒数排名（MRR）越高，表示目标原文通常越靠前。

| 检索配置 | 找到目标原文 | MRR |
| --- | ---: | ---: |
| 原医学路径 | 0 / 12 | 0.000 |
| 扩充文档 | 10 / 12 | 0.390 |
| 扩充文档 + 图谱 | 10 / 12 | 0.390 |
| 扩充文档 + 图谱 + 分流排序 | **12 / 12** | **0.933** |

这组开发题上，单独加入图谱没有改善原文排名，加入分流排序后才观察到提升。样本量小，指标只衡量检索表现，无法推断医学准确率或临床效果。[查看实验设计、失败记录与限制](docs/v3-engineering-acceptance.md)

[逐题检索记录](evaluation/v3-engineering-retrieval-batch17.json) 中仍有一题的目标原文排在第 5 位。12/12 表示目标原文进入了返回范围。

### 18.6 真实模型接口与图谱来源回查

[接口对照记录](evaluation/v3-engineering-comparison-receipt-batch17.json) 使用 8 个固定合成问题，覆盖家庭、通用、混合、缺少依据及急症场景。其中 6 题设有本地目标资料。

| 配置 | 非空最终答案 | 目标原文可定位 | 目标图事实可回查 |
| --- | ---: | ---: | ---: |
| 基础模型 API | 8/8 | 不适用 | 不适用 |
| 另一模型 API | 6/8 | 不适用 | 不适用 |
| MedQA 文档 | 8/8 | 6/6 | 0/6 |
| MedQA 文档与图谱 | 8/8 | 6/6 | 6/6 |

图谱组在这 6 题上增加了可回查的关系事实。另一模型在开封食品和急症问题上返回空内容，按失败记录。实验没有进行医学专业评分，无法据此对模型的医学能力排名。

### 18.7 性能与安装验证

[冷启动记录](docs/v3-engineering-acceptance.md) 中，同一脚本单轮观察到首个医学问题耗时由 32.121 秒降至 25.568 秒。依赖加载、硬件和模型网络会影响耗时。[新卷恢复验证](docs/v3-release-readiness.md) 另记录 93/93 条活动家庭事实的来源回查。两项结果均限于当时的本地环境。

---

## 19. 项目亮点

| 技术设计 | 解决的问题 | 关键实现 |
| --- | --- | --- |
| **双路检索与证据融合** | 同一概念可能同时出现在文档和图节点中。合并重复项时保留原始出处。 | [Evidence Fusion](src/evidence_fusion.py) |
| **安全优先的状态图** | 遇到紧急求助时跳过普通队列，个人诊断与剂量问题保留专业边界。 | [急症规则](src/medical_core/emergency.py) · [Agent](src/agent.py) |
| **可解释的回答决策** | 分开记录安全风险、检索覆盖和引用信号，支持追查为什么保留、修订或拒绝回答。 | [可靠性决策](evaluation/reliability_decision.py) |
| **版本化来源链** | 判断摘要、原文和图事实是否来自同一版资料，支持核对更新影响。 | [专题治理](src/knowledge_governance.py) · [来源目录](data/source-catalog.json) |
| **按问题组织阅读** | 从旧问继续追问时能找回原来的摘记、证据、草稿和引用。 | [阅读工作台](web/src/components/reading-desk.tsx) |
| **受控工具与观测** | MCP 和 HTTP 共用只读工具。请求标识、处理事件和结构化日志便于排查异常。 | [工具层](src/tools/medical_tools.py) · [监控](src/monitoring.py) |
| **多模态隐私控制** | 可先遮挡图片，在浏览器识别并校对，再决定是否上传或发送文字。 | [Web 组件](web/src/components/) · [视觉客户端](src/vision_client.py) |
| **可复现的知识环境** | 索引、镜像、图谱种子和来源版本可独立校验，保留旧分支和隔离实验环境。 | [安装工具](scripts/prepare_v3_install.py) · [来源与许可](data/SOURCES.md) |

---

## 20. 当前限制

- **覆盖有限**　医学人工核心和家庭专题都有明确范围。通用回答没有实时联网检索能力，资料也可能随指南更新而过期。
- **安全与医学评价**　规则可能误判或漏判，生成内容有不确定性。尚缺独立医学专业评价与普通用户理解测试。
- **证据核验**　原文可定位、语义支持和个人适用性需要分别判断。机器核验默认关闭，核实说法入口只覆盖两个基础专题。
- **有限记忆**　服务端使用短上下文，摘记和草稿只在当前页面保留。跨会话长期记忆尚未实现。
- **图谱和延迟**　标准 v3 启动流程依赖独立 Neo4j。运行期间图服务不可用会减少结构化证据。冷启动仍需加载检索依赖和嵌入模型。
- **实验隔离**　Reranker 和大规模 CMeIE 扩展库尚未纳入默认问答链路。
- **多模态环境**　语音功能取决于浏览器和系统。本地 OCR 可能需要下载语言资源，云端识图依赖视觉模型。图片识别仅辅助提取文字，无法判断个人检查结果。

---

## 21. 后续规划（Future Work）

以下为工程与研究方向。各项验收范围与进度见 [v3 执行清单](docs/v3-execution-checklist.md)。

- **检索与知识扩充**　比较 top-k、Reranker 与专题排序，保留无增益和错误案例，跟踪来源更新对图事实的影响。
- **独立评测**　扩大未参与开发的题集，按许可评估公开医疗 QA 基准，分别考察原文召回、回答支持度和安全边界。
- **安全与用户验证**　补充真实表达、否定句和多轮风险场景，在合适条件下开展专业复核及用户理解测试。
- **多轮上下文**　评估更长窗口、摘要记忆与用户可控的保留政策，持续区分对话背景和检索证据。
- **部署与运维**　验证持续部署、并发容量、身份认证、配额、敏感数据保留和审计策略。
- **端到端测试**　扩展 Playwright 的移动端、无障碍、断线恢复与跨问题引用覆盖。

---

## 22. License

项目源码采用 [MIT License](LICENSE)。第三方依赖、模型、公开摘录、外部数据集及其派生索引分别适用各自的许可和使用条件。使用或再分发前请阅读[数据来源说明](data/SOURCES.md)，并核对相应发布方的条款。

---

## 23. Disclaimer（免责声明）

> ⚠️ **医疗免责声明**
>
> 本项目提供的信息**仅供参考，不能替代专业医生的诊断和治疗建议**。如有具体健康问题，请及时咨询持证医师或前往正规医疗机构就诊。在紧急情况下，请立即拨打急救电话（中国大陆拨打 120）。
>
> 本项目仅用于**学习、研究与演示**，不对任何因使用本项目内容而产生的后果负责。

---

## Research Potential（科研方向）

本项目支持以下研究方向。

- **KG + RAG** 融合检索与证据融合。
- **医疗领域 RAG** 的安全感知（Safety-aware RAG）设计。
- **检索质量评估**（M1/M2/MRR 与证据排序）。
- **可靠性与不确定性建模**（拒答决策、grounded answer）。
- **结构化知识摄入**（LLM-free 知识图谱构建）与混合检索。

> 本项目当前为**工程系统与实验基础**，尚未发表论文。引用本项目的评估方法 / 数据时请标注出处并遵守数据源许可。

---

## 联系方式 / 贡献

欢迎提交 Issue 或 Pull Request。请用虚构示例说明复现步骤，避免附上患者信息、密钥或私有日志。开发前可查阅[本地开发说明](docs/v3-local-development.md)和[更新记录](CHANGELOG.md)。

[返回目录](#目录)
