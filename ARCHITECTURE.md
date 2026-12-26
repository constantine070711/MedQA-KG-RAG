# ARCHITECTURE.md — 系统架构文档

> 当前版本: v3 开发分支，继承 v2 应用与 v1 核心并按任务修复；未宣布 v3 正式发布。
> 更新于 2026-12-27。下方 v2/Phase 章节保留为基础与历史说明，当前差异以 v3 节为准。
> CBLUE 扩展与 Reranker 仍保持独立实验边界。
> 底座: LightRAG 1.5.4

---

## v3 当前增量架构

当资料未覆盖问题或可靠性偏低时，API 与 Web 明示依据不足。药品概览仅豁免明确标注的包装规格，剩余文本仍检查具体剂量、服药频次与个人诊断。急症和危机处理优先。

2026-12-26 · Web 的 MedQAWorkspace 按当前问题绑定回答、检索记录与最多六轮历史快照。TopicReading 读取专题原文，reading-desk 提供页面内摘记和问题选择。新问题独立开始，旧问可回看。机器核验、API 和知识数据边界沿用既有规则。 摘记可回到原句，未发送的草稿和所引用的说明按问题分别保留。资料栏优先显示可用的出处、片段和适用条件，内部标识可在“检索记录”中查看。

2026-12-26 · 首屏增加通俗解释、原文依据和适用边界三项价值提示。已完成回答提供本页推荐追问和本页反馈状态，反馈不写入后端。该批仅改 Web 展示层，不改变 API、Agent、检索或安全逻辑。

2026-12-26回答阅读顺序微调：匹配到专题时先展示通俗说明与原文入口，再展示模型回答；右侧资料面板固定显示向量片段、实体关系和图谱命中计数，详情仍按证据/图谱/引用分区滚动。仅改变Web呈现，不改变API字段、检索逻辑或核验语义。

2026-12-26停止生成修复：浏览器端在 `/api/chat/stream` 已建立响应后也监听 `AbortSignal`，主动取消挂起的 `ReadableStream` reader，并在读取前后及事件块处理前丢弃已取消事件。后端的断开连接取消路径不变；这只修复客户端停止操作的及时性。

同日交互回归修复：停止请求可能在原按钮的指针序列结束前完成，恢复发送按钮后同一次点击会再次提交原问题。工作区记录停止中的问题并短暂拦截同题提交，同时保留停止后编辑或稍后重试的入口。

2026-12-25前端视觉批次最终以 v2 工作台作为 V3 视觉基线：保留三栏布局、网格画布、紧凑首屏、示例卡片、检索模式切换与右侧 EvidencePanel，在原表面接入 V3 家庭/通用示例、资料摘要、来源详情、OCR、隐私和安全能力。该批仅改 Web 展示层，不改变 API、Agent、Neo4j 或知识数据。

第十八批补齐首次安装边界：API依赖、私有图配置模板、独立V3索引目录、白名单缓存迁移与本地前置检查；模型响应缓存不随迁移复制。图镜像从新卷恢复与当前持久卷归档数量分别报告。[安装入口](docs/v3-installation.md)及[数据流图](docs/v3-demo-guide.md)为最新操作说明。

第十七批冷检索构建使用asyncio工作线程及共享shield初始化task，成功保存/失败重试；Embedder线程内锁定共享模型编码，deepcopy资源共享兼容LightRAG。runtime普通请求继续串行保护，急症绕过，SSE final附queue/agent/节点耗时；家庭/通用仍懒加载。首屏对齐家庭与通用能力。知识包未增，[范围与失败](docs/v3-engineering-acceptance.md)。

第十六批family-practical-topics.json加入统一加载/来源治理，官方32专题99摘录，家庭93活动事实。检索按不重复计数的要点词排序、保留中文储存/条件化饮水范围；混合生成同次返回health_answer/general_answer，来源回退只约束健康部分，技术段逐句保守过滤后拼接，再做原完整回答安全校验。无额外生成调用；词汇过滤非语义核验。当前规模、真实失败和Docker见[第十六批](docs/v3-batch16-practical.md)，下文此前规模为历史。

第十五批以family-extended-topics.json扩至24官方专题/78摘录、72条活动家庭事实；中文/地区/人群过滤及专题轮转预算进入同一入口。answer_grounding约束来源标签和标签/日期专题回答边界；普通有效引用不等于语义核验。knowledge_governance统一暂停文档/关系/家庭图中的待审、撤回及冲突事实，重建镜像与应用重启后生效，归档和活动版本继续对齐。独立缓存及start/stop脚本已接原日常v3。新图总949节点/1438关系含归档，通用问答仍走模型。详见[第十五批](docs/v3-batch15-family.md)及[运行维护](docs/v3-family-operations.md)。下方逐批和旧Phase说明为历史，规模以本段为准。

第十四批将nutrition-food-topics.json并入独立专题文档索引，新增7专题/28事实，通过版本化Fact/Quote/Passage/SourceDocument进入综合Docker。对象增加FoodGroup、Nutrient、LabelTerm、FoodHandling和StorageCondition，查询标签受控，事实条件和机构从真实来源传至模型和证据面板。食品计量仅在非医疗的明确食品语境识别，药物/补充剂/频次仍拦截；下一行相邻引用保持精确文本区间且不推断语义支持。[验证与边界](docs/v3-batch14-nutrition.md)

第十三批由 graph_sources 以当前人工关系核对旧临床边的主谓宾和章节，把原文送入提示词及当前回答证据。旧文件名标签仅经确切内容和指纹恢复到完整来源路径，原文关联保持未核验。显式提供的官方专题和临床原文优先于普通检索实体保留。范围与新题结果见[本批验收](docs/v3-batch13-review.md)。

综合图谱使用独立 Compose 文件 docker-compose.v3-knowledge.yml，项目 medqa-v3-knowledge，专属数据卷和本机 17474/17687 端口。镜像包含现有医学索引图、人工实体关系和家庭健康事实，启动校验并幂等导入事务后才提供健康状态。详见[运行说明](docs/v3-docker-knowledge.md)。

第十二批在安全检查后识别医疗、家庭健康、通用与混合问题。医疗继续使用 LightRAG；家庭健康由专题别名与段落词匹配独立短摘录，Neo4j 返回同版本的事实、条件与原句定位。图谱不可用时仍能使用专题原文。通用问题直接调用模型，混合问题区分有来源的健康内容和通用解释。事实来源链与隔离部署详见[扩容报告](docs/v3-knowledge-expansion.md)。

第十一批按明确类型/人群选择专题，泛称糖尿病不默认2型；coverage_notes进入提示词、阅读与核实。api/request_tasks.py拥有并清理操作和断开监测任务，断开499、超时504。普通问答排队45秒/处理120秒；首次Agent初始化共享任务，RAG初始化成功后才保存。同步图读取用工作线程，取消不能强行终止线程。页面核实30秒上限，SSE空闲90秒、final/error后释放reader。[本批审核](docs/v3-batch11-review.md)记录实际范围。

第十批新增POST /api/health-claims/check和POST /api/topics。前者仅对用户确认的最多3条说法与已安装专题原文比较，不带聊天历史、不生成诊断；同页原句归组、一次核验调用、25秒上限，普通聊天默认关闭/12秒不变。唯一逐字摘录定位后仍执行严格校验，前端再次检查Unicode位置。模型支持/冲突/不足是机器判断，失败保留未核验。

配套专题阅读独立于AI回答，简明与详细共用完整项目中文说明和scope，详细增加英文原文；关系卡保留风险/机制语义和出处。文字来自已整理专题，不对任意AI答案再生成医学简写。大字与朗读按当前视图，切换/新问题/清空停止，浏览器在线声音去向继续提示。新接口不写生产索引或Neo4j，主动核实共用chat限流桶。详见[第十批审核](docs/v3-batch10-review.md)。

沿用 Next.js → FastAPI/SSE → LangGraph Agent → LightRAG/Neo4j 的主链路，
增加出处、按回答绑定的证据和用户可理解的状态。v3 修改了已确认有缺陷的提示词、安全和请求传递，
下方保留早期实现记录，当前行为以 v3 增量说明为准。

| 层 | 当前组件与职责 |
|---|---|
| 浏览器 | 普通任务入口；按回答选择证据；候选结论/原文弹窗；高级检索设置；失败重试保留原问题、模式与历史 |
| 浏览器本地 | consultation-checklist.tsx 整理用户自述；image-redactor.tsx 将遮挡写入导出的PNG；识图清除/关闭阻止旧结果回填 |
| API | 模式与历史校验；普通请求排队与开始处理分开；明确急症在锁与初始化前优先响应；GET /api/sources返回安装目录来源清单 |
| Agent与检索 | 实际LightRAG模板保留文档和安全指令；动态图谱/背景转义；本轮专题输入与资料对应；no_results与依赖异常区分 |
| 证据 | answer_evidence.py按最终文本Unicode码点生成候选句位置、原文和显式引用关联；来源恢复仅允许唯一完整文本匹配 |
| 可选核验 | claim_verification.py单批限额/超时、逐字摘录校验，支持/矛盾/不足显示机器判断，默认关闭或失败时未核验 |
| 版本化资料 | knowledge_topics.py + core-topics.json：2个CDC专题6条短摘录、项目解释及2条来源关系；审计脚本列出资料变更影响 |

七节点继续保留：safety_check → neo4j_retrieve → build_prompt → generate → analyze → decide → finalize。
明确急症由API与Agent提前短路为固定求助响应，不进入普通检索/生成。普通工作流的LightRAG检索与生成处于同一generate调用，
页面将该等待段描述为“检索资料并组织回答”；answer_delta是在生成完成后输出的文本片段，不代表模型实时逐token生成。

专题使用显式主题词匹配，不是语义排名；原句与项目解释分别标识。若旧索引明确无结果但本轮专题有资料，
由专题提示词生成一次；依赖异常显示可重试错误，不进入无资料补充路径。新专题不写生产索引或Neo4j，
关系注册记录不等于全库已有边获专业核验。

资料返回、原文支持与个人适用性分别表达；confidence/M12保留内部含义，不展示为医学正确概率。
机器核验不能替代医学专业复核，当前缺少独立临床标签和陌生用户效果验证。

AI识图在用户点击识别后上传当前选择/已保存处理图；Canvas遮挡改变像素并重新导出文件。
本地OCR不上传图片，可能下载识别组件；清除页面不能撤回已发送内容或删除服务商、后端日志和缓存。
沟通清单在弹窗本地编辑，不自动从AI答案推断诊断或个人方案。

本轮环境：Next.js16.5.3、React19.3.1、Python3.11.9、LangGraph1.2.9、LightRAG1.5.4，
实际链路使用BAAI/bge-small-zh-v1.5和配置返回的deepseek-v4-flash。没有更换底座或自动接入扩展实验库。

详见[证据契约](docs/v3-claim-evidence-contract.md)、[机器核验](docs/v3-claim-verification.md)、
[第九批审核](docs/v3-batch9-review.md)和[评测方案](docs/v3-evaluation-plan.md)。

---

## 0. v2 应用架构

v2 不重写医疗检索核心，而是将 v1 已有的安全、检索、证据融合和可靠性决策
暴露给现代 Web 应用。

```
Next.js 16 + TypeScript evidence workspace
  ├── conversation and streamed answer
  ├── workflow state and tool trace
  ├── evidence inspector and graph view
  ├── Web Speech API voice input / playback
  ├── DeepSeek multimodal image recognition
  └── Tesseract.js local OCR fallback
                  │
                  │ SSE + HTTP JSON
                  ▼
FastAPI v2 gateway
  ├── POST /api/chat/stream
  ├── GET  /api/tools
  ├── POST /api/tools/execute
  ├── POST /api/vision/extract
  └── GET  /api/health, /api/meta
                  │
                  ▼
MedQAAgent LangGraph StateGraph
  safety_check
    -> neo4j_retrieve
    -> build_prompt
    -> generate
    -> analyze
    -> decide
    -> finalize
                  │
        ┌─────────┼──────────┐
        ▼         ▼          ▼
    LightRAG    Neo4j      MedicalToolbox
                         / MCP stdio server
```

### 0.1 Application Components

| Layer | Component | Responsibility |
|---|---|---|
| Browser | `web/src/components/medqa-workspace.tsx` | Conversation, streaming, input controls, evidence drawer |
| Browser | `web/src/components/evidence-panel.tsx` | Safety, reliability, tool trace, sources, citations, triples |
| Browser | `web/src/hooks/use-speech.ts` | Mandarin speech recognition and answer playback |
| Browser | `web/src/components/image-ocr-dialog.tsx` | AI vision / local OCR modes, editable text, supported-entity lookup |
| API | `api/main.py` / `src/vision_client.py` | Validated image upload and OpenAI-compatible multimodal extraction |
| API | `api/runtime.py` | LangGraph node updates to SSE events and answer chunks |
| API | `api/toolbox.py` | Controlled HTTP tool execution |
| MCP | `mcp_server/medqa_mcp.py` | Five read-only tools over stdio |
| Core | `src/agent.py` | Inherited seven-node medical question workflow |
| Core | `src/tools/medical_tools.py` | Whitelisted LightRAG/Neo4j tool implementation |

### 0.2 SSE Event Contract

```text
status         safety / retrieval / fusion / generation / analysis / decision
tool           tool name, status, summary, elapsed time
answer_delta   streamed answer text
final          complete Agent response envelope
error          sanitized user-facing error
```

The server also emits SSE heartbeat comments while long generation is running.

### 0.3 Tool and MCP Boundary

- Tool names and argument names are whitelisted.
- Limits, enums, and string lengths are validated before execution.
- Cypher remains parameterized and read-only.
- No tool accepts arbitrary Cypher or file paths.
- The browser uses SSE traces for display; external agents can use the same
  retrieval tools through MCP.

### 0.4 Multimodal Boundary

- Voice recognition and speech synthesis run in the browser.
- AI vision sends the selected image only to the backend `/api/vision/extract`
  endpoint and the configured multimodal provider; the backend does not persist
  the original image.
- Local OCR remains available with Tesseract.js `chi_sim+eng` and never uploads
  the source image.
- AI failure automatically falls back to local OCR.
- OCR text is editable and does not automatically become medical evidence.
- Supported disease/drug entities can generate general knowledge questions,
  but no tool diagnoses an individual from an image.

### 0.5 Version Boundary

- `v1.0.0`: frozen Streamlit application and its verified retrieval core.
- `v2`: Next.js/FastAPI application, tools, MCP, voice, and image OCR.
- The historical sections below document the inherited v1 core and remain
  authoritative for retrieval, safety, evidence fusion, and evaluation.

---

## 1. 系统架构总览

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         医疗智能问答系统 (MedQA)                              │
│                     Medical Knowledge Graph + RAG System                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                     Web UI Layer (Phase 8)                             │ │
│  │                        Streamlit App                                   │ │
│  │              ┌─────────────┬─────────────┬────────────┐               │ │
│  │              │  对话界面    │  来源引用    │  KG可视化   │               │ │
│  │              └─────────────┴─────────────┴────────────┘               │ │
│  └────────────────────────────────┬──────────────────────────────────────┘ │
│                                   │                                         │
│  ┌────────────────────────────────┼──────────────────────────────────────┐ │
│  │                    Agent Layer (Phase 7)                               │ │
│  │                       LangGraph Workflow                               │ │
│  │                                                                        │ │
│  │     ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐     │ │
│  │     │ 意图判断  │───▶│ 路由分发  │───▶│ 多路检索  │───▶│ 结果融合  │     │ │
│  │     │ (分类器)  │    │ (Router) │    │ (并行)    │    │ (Merge)  │     │ │
│  │     └──────────┘    └──────────┘    └──────────┘    └──────────┘     │ │
│  └────────────────────────────────┬──────────────────────────────────────┘ │
│                                   │                                         │
│  ┌────────────────────────────────┼──────────────────────────────────────┐ │
│  │                    Retrieval Layer (当前核心)                           │ │
│  │                       LightRAG Engine                                  │ │
│  │                                                                        │ │
│  │     ┌────────────────────────────────────────────────────────────┐    │ │
│  │     │                    Query Processing                         │    │ │
│  │     │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐      │    │ │
│  │     │  │  naive   │ │  local   │ │  global  │ │   mix    │      │    │ │
│  │     │  │(纯向量)   │ │(实体邻居) │ │(全局关系) │ │(全混合)  │      │    │ │
│  │     │  └──────────┘ └──────────┘ └──────────┘ └──────────┘      │    │ │
│  │     └────────────────────────────────────────────────────────────┘    │ │
│  │                                                                        │ │
│  │     ┌────────────────────────────────────────────────────────────┐    │ │
│  │     │                  Indexing Pipeline                          │    │ │
│  │     │  文本 → 分块 → 实体抽取 → 关系抽取 → 向量化 → 图合并 → 索引  │    │ │
│  │     └────────────────────────────────────────────────────────────┘    │ │
│  └────────────────────────────────┬──────────────────────────────────────┘ │
│                                   │                                         │
│  ┌────────────────────────────────┼──────────────────────────────────────┐ │
│  │                      Storage Layer                                    │ │
│  │                                                                        │ │
│  │     ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │ │
│  │     │  Graph Store │  │ Vector Store │  │   KV Store   │             │ │
│  │     │              │  │              │  │              │             │ │
│  │     │  [MVP]       │  │  [MVP]       │  │  [MVP]       │             │ │
│  │     │  NetworkX    │  │  NanoVectorDB│  │  JSON        │             │ │
│  │     │              │  │              │  │              │             │ │
│  │     │  [Target]    │  │  [Long-term] │  │  [Target]    │             │ │
│  │     │  Neo4j       │  │  NanoVectorDB│  │  JSON        │             │ │
│  │     └──────────────┘  └──────────────┘  └──────────────┘             │ │
│  └────────────────────────────────┬──────────────────────────────────────┘ │
│                                   │                                         │
│  ┌────────────────────────────────┼──────────────────────────────────────┐ │
│  │                      External Services                                │ │
│  │                                                                        │ │
│  │     ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │ │
│  │     │  DeepSeek    │  │  bge-small   │  │  HuggingFace │             │ │
│  │     │  API (LLM)   │  │  (Embedding) │  │  (模型下载)   │             │ │
│  │     └──────────────┘  └──────────────┘  └──────────────┘             │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 数据流 (Data Flow)

### 2.1 文档索引流程 (Indexing)

```
                          ┌─────────────┐
                          │  医疗文档     │
                          │ .txt/.pdf    │
                          └──────┬──────┘
                                 │
                                 ▼
                    ┌────────────────────────┐
                    │   Document Parser       │
                    │   LightRAG native/docling│
                    │   提取纯文本              │
                    └────────────┬───────────┘
                                 │
                                 ▼
                    ┌────────────────────────┐
                    │   Text Chunker          │
                    │   token_size=1200       │
                    │   overlap=100            │
                    └────────────┬───────────┘
                                 │
                    ┌────────────┼────────────┐
                    ▼            ▼            ▼
            ┌──────────┐ ┌──────────┐ ┌──────────┐
            │  Chunk 1 │ │  Chunk 2 │ │  Chunk N │
            └────┬─────┘ └────┬─────┘ └────┬─────┘
                 │             │             │
                 ▼             ▼             ▼
         ┌───────────────────────────────────────────┐
         │         LLM Entity & Relation Extraction   │
         │         DeepSeek API (extract role)        │
         │                                            │
         │  Input:  text chunk                        │
         │  Output: entities[] + relations[]          │
         │  Cache:  KV Store (避免重复调用)            │
         └───────────────────┬───────────────────────┘
                             │
                 ┌───────────┼───────────┐
                 ▼           ▼           ▼
         ┌──────────┐ ┌──────────┐ ┌──────────┐
         │ Entities │ │Relations │ │  Chunks  │
         │ bge-small│ │ bge-small│ │ bge-small│
         │ Embedding│ │ Embedding│ │ Embedding│
         └────┬─────┘ └────┬─────┘ └────┬─────┘
              │             │             │
              ▼             ▼             ▼
    ┌─────────────────────────────────────────────┐
    │              Storage Layer                   │
    │                                              │
    │  Graph Store  ◀── Entities + Relations       │
    │  Vector Store ◀── Embedding Vectors          │
    │  KV Store     ◀── LLM Cache + Metadata       │
    └─────────────────────────────────────────────┘
```

### 2.2 查询检索流程 (Query)

```
                          ┌─────────────┐
                          │  用户问题     │
                          │  "糖尿病症状" │
                          └──────┬──────┘
                                 │
                                 ▼
                    ┌────────────────────────┐
                    │   Keyword Extraction    │
                    │   LLM (keyword role)    │
                    │   hl_keywords: 糖尿病    │
                    │   ll_keywords: 症状      │
                    └────────────┬───────────┘
                                 │
            ┌────────────────────┼────────────────────┐
            │                    │                    │
            ▼                    ▼                    ▼
   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
   │  Local Graph │    │ Global Graph │    │  Naive Vector│
   │  Retrieval   │    │  Retrieval   │    │  Retrieval   │
   │              │    │              │    │              │
   │ 1. 向量搜实体  │    │ 1. 向量搜关系  │    │ 1. 向量搜文本块│
   │ 2. 遍历1-hop  │    │ 2. 获取全局主题│    │ 2. Top-K返回  │
   │   邻居实体+关系│    │ 3. 扩展上下文  │    │              │
   └──────┬───────┘    └──────┬───────┘    └──────┬───────┘
          │                   │                    │
          └───────────────────┼────────────────────┘
                              │
                              ▼
                 ┌────────────────────────┐
                 │   Round-Robin Merge     │
                 │   去重 + 截断 (token限额)│
                 └────────────┬───────────┘
                              │
                              ▼
                 ┌────────────────────────┐
                 │   (Optional) Rerank     │
                 │   bge-reranker-v2-m3   │
                 └────────────┬───────────┘
                              │
                              ▼
                 ┌────────────────────────┐
                 │   Context Assembly      │
                 │   entities + relations  │
                 │   + chunks → prompt     │
                 └────────────┬───────────┘
                              │
                              ▼
                 ┌────────────────────────┐
                 │   LLM Generation        │
                 │   DeepSeek (query role) │
                 │   System Prompt:        │
                 │   "你是医疗知识助手..."  │
                 └────────────┬───────────┘
                              │
                              ▼
                 ┌────────────────────────┐
                 │   Final Answer          │
                 │   + Source References   │
                 └────────────────────────┘
```

### 2.3 MVP 已验证的数据流

```text
data/raw/medical_knowledge.txt  (5条医疗知识, 1375字符)
    │
    ▼
LightRAG.ainsert(text)
    │
    ├── Chunk: 2个文本块 (token_size=1200, overlap=100)
    ├── Extract: 38个实体 + 33条关系 (DeepSeek LLM)
    ├── Embed: bge-small-zh-v1.5 (512d) → 向量化
    └── Store: NetworkX (图) + NanoVectorDB (向量) + JSON (KV)
    │
    ▼
LightRAG.aquery("2型糖尿病有哪些常见症状?", mode=mix)
    │
    ├── Keywords: "糖尿病" + "症状" (LLM提取)
    ├── Local: 实体"2型糖尿病"向量匹配 → 1-hop邻居实体+关系
    ├── Global: 关系"症状"向量匹配 → 全局关系上下文
    ├── Naive: 块向量匹配 → top-2 chunks
    ├── Merge: round-robin → 去重 → 截断
    └── LLM: DeepSeek 生成回答 + 来源引用
    │
    ▼
"2型糖尿病的常见症状主要包括... (附References)"
```

### 2.4 Phase 7 Agent 工作流（已实现，src/agent.py MedQAAgent）

```
用户问题 → [safety_check] SafetyChecker + 分层安全 prompt
               │ 条件边 route_after_safety
               ├── BLOCKED → [decide] 5C ReliabilityDecision → [finalize] 拒答
               └── 正常 → [neo4j_retrieve] F5 mentions + _retrieve_neo4j（只读, 不可达降级）
                          → [build_prompt] F5 build_fusion_prompt（安全 prompt + 证据段）
                          → [generate] RAGEngine.query_with_context（唯一一次 LLM generation, 缓存开关）
                          → [analyze] 三层拒答/回答安全 / citation / B4 信号 / M8-M12（零 LLM）
                          → [decide] 5C ReliabilityDecision（终端门, 复用不重写）
                          → [finalize] F5 fuse_evidence + 展示层输出信封
```

约束（G1/G2 已验证）: 非 BLOCKED 恰 1 次 generation；BLOCKED 0 次 generation + 0 次 Neo4j 检索；
无 intent/rewrite/reflection/retry/judge LLM；不自动重检索。工作流实现见 `src/agent.py`。

### 2.5 Phase 8 Web UI 层（已实现，app/）

```
用户浏览器
  → app/streamlit_app.py（薄渲染层：chat + 分区展示 + KG expander）
      → MedQAAgent.run(question)（唯一 Agent 调用；持久事件循环驱动）
          → [内部] LightRAG + Neo4j + LLM + 5C 决策
  → final_response → app/ui_helpers.py（纯函数格式化）
      → 回答 / 安全 / 可靠性 / 证据与来源（overview·LightRAG·Neo4j·KG·引用·覆盖）/ 系统状态 / 调试
```

边界与关键设计：
- **UI 只调用 MedQAAgent**，不直接接触 LightRAG / Neo4j / LLM / ReliabilityDecision / Evidence Fusion。
- **Neo4j 四态**（`format_neo4j_evidence`）：not_checked（BLOCKED 未检索）> unavailable > hit > no_hit。
- **KG 可视化**（`build_kg_graph_data` + pyvis 0.3.2，**in_line 内联 vis.js，零 CDN**）：仅 hit 渲染，≤20/20，只消费 `sources` 含 `neo4j_graph` 的 evidence；networkx 确定性布局 + 关闭物理 + 延迟 fit（居中不漂移）。
- **持久事件循环**（`run_agent_sync`）：解决 Streamlit 同步脚本下 naive `asyncio.run` 的跨循环 bug。

### 2.6 Phase 9 多轮对话 Memory（已实现，方案 B）

```
用户第 N 轮提问 Q_N
  → app/streamlit_app.py
      memory = build_conversation_context(st.session_state["history"])   # 最近≤3轮合格Q/A，脱敏，≤600字符
      fr = run_agent_sync(agent, Q_N, conversation_context=memory)
          → MedQAAgent.run(Q_N, conversation_context=memory)
              → _init_state(Q_N)
              → ainvoke(input, config={"configurable": {"conversation_context": memory}})  # 不进 AgentState
                  safety_check(Q_N)          # 只当前问题
                  → (BLOCKED 短路 decide) / neo4j_retrieve(Q_N)      # 只当前问题
                  → build_prompt: base_safety_prompt + Neo4j证据段 + [<conversation_context> 背景段]
                  → generate(Q_N, system_prompt)   # 恰 1 次 generation
                  → analyze / decide / finalize     # 全当前轮
  → history 追加 {Q_N, final_response}（供展示 + 下一轮 memory）
```

边界与关键设计：
- **Memory = 对话背景，不是 evidence/citation/retrieval/state 事实**：唯一进入位置是 `_build_prompt` 在 generation 前追加的 system_prompt `<conversation_context>` 段；经 invoke config 传递，**不新增 AgentState 字段**。
- **当前轮为唯一事实源**：SafetyChecker / LightRAG / Neo4j / Evidence Fusion / Citations / Coverage / ReliabilityDecision 全部只针对当前问题。
- **过滤**（`_memory_turn_is_eligible`）：error / blocked / refusal 轮不进入 Memory。
- **SAFE 无证据 + memory**：`_MEMORY_SAFE_BASE` 打底并保留 `{context_data}` 占位符，保证当前轮向量检索仍进入 prompt。
- **隔离**：memory 来自 `session_state["history"]`（每 tab 隔离）；清空对话即清空 memory；无 thread_id / checkpointer / MemorySaver。

---

## 3. 模块关系图

```
┌─────────────────────────────────────────────────────────────┐
│                        app.py (Phase 8)                      │
│                      Streamlit Web UI                        │
│                    调用 agent.query()                         │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────┼────────────────────────────────┐
│                   src/agent.py (Phase 7)                      │
│                   LangGraph Workflow                          │
│                                                               │
│   StateGraph:                                                 │
│   user_input → classify_intent → route → retrieve → merge    │
│                                     │                        │
│                    ┌────────────────┼────────────┐           │
│                    ▼                ▼            ▼           │
│              Vector RAG      KG Retrieval   Hybrid(LightRAG) │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────┼────────────────────────────────┐
│                  src/rag_engine.py (Phase 2)                  │
│                      LightRAG Wrapper                         │
│                                                               │
│   class RAGEngine:                                            │
│     - __init__(working_dir, llm, embedder)                   │
│     - initialize()              # 初始化存储                  │
│     - insert_documents(texts)   # 索引文档                   │
│     - query(question, mode)     # 检索+生成                   │
│     - get_cache_stats()         # 缓存统计                   │
└──────────┬──────────────────────┬────────────────────────────┘
           │                      │
    ┌──────┼──────────┐    ┌──────┼──────────┐
    ▼      ▼          ▼    ▼      ▼          ▼
┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐
│embed │ │ llm  │ │data  │ │vector│ │ kg   │ │config│
│der.py│ │client│ │loader│ │store │ │build │ │.py   │
│      │ │.py   │ │.py   │ │.py   │ │er.py │ │      │
├──────┤ ├──────┤ ├──────┤ ├──────┤ ├──────┤ ├──────┤
│bge   │ │Deep  │ │PDF   │ │Chroma│ │Neo4j │ │.env  │
│small │ │Seek  │ │TXT   │ │DB    │ │Cypher│ │加载  │
│zh    │ │API   │ │Chunk │ │      │ │实体/ │ │配置  │
│512d  │ │OpenAI│ │      │ │      │ │关系  │ │常量  │
│      │ │兼容  │ │      │ │      │ │抽取  │ │      │
└──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘
     │        │        │         │         │
     └────────┴────────┴─────────┴─────────┘
                      │
            外部服务 / 本地模型
     ┌────────────────┼────────────────┐
     ▼                ▼                ▼
┌──────────┐  ┌──────────────┐  ┌──────────┐
│ DeepSeek │  │ bge-small-zh │  │ Neo4j    │
│ API      │  │ (本地CPU)     │  │ (后续)    │
└──────────┘  └──────────────┘  └──────────┘
```

### 当前模块状态

| 模块 | 文件 | 状态 | 说明 |
|------|------|:--:|------|
| Config | `src/config.py` | ✅ | 统一配置管理 (dataclass + 单例) |
| Embedder | `src/embedder.py` | ✅ | bge-small-zh-v1.5, 512d |
| LLM Client | `src/llm_client.py` | ✅ | DeepSeek API (v4-flash) |
| Data Loader | `src/data_loader.py` | ✅ | 多格式 + YAML frontmatter + metadata |
| RAG Engine | `src/rag_engine.py` | ✅ | LightRAG 封装 (索引/查询/缓存) |
| Metadata | `src/metadata.py` | ✅ | 元数据注册表 + JSON/Cypher 导出 |
| Neo4j Utils | `src/neo4j_utils.py` | ✅ | Schema DDL + 节点/关系 Cypher 导出 |
| Medical Core | `src/medical_core/` | ✅ | 实体/关系/安全规则 |
| Vector Store | NanoVectorDB (默认) | ✅ | JSON 文件存储 |
| Graph Store | NetworkX (默认) | ✅ | GraphML 文件 (380节点 + 422边) |
| **数据管道** | **src/pipeline/** | ✅ | Adapter→Transformer→Validator→Writer |
| **EntityRegistry** | medical_core/entities.py | ✅ | 已填充 14 个领域实体 (Phase 4) |
| VectorStore 抽象 | `src/vector_store.py` | ✅ | 抽象接口 (Phase 4) |
| ChromaDB | — | ⚫ | 已放弃 (LightRAG 1.5.4 已弃用) |
| Neo4j 连接 | `src/neo4j_utils.py` | ✅ | F1: Neo4jConnection 实现 (connect/execute/事务/批量/异常) + get_neo4j_connection 工厂 |
| Neo4j Schema | `src/neo4j_utils.py` | ✅ | F1: bootstrap() 幂等 + verify_schema() (SHOW 校验) |
| Neo4j 容器 | `docker-compose.yml` | ✅ | F1: medqa-neo4j (neo4j:5.26-community, volume, 7474/7687, 认证 .env 注入) |
| **图数据导入** | `src/graph_import.py` + 2 scripts | ✅ | F2: graphml 原始层 380/422 + curated 临床层 9+5, 参数化 UNWIND 幂等, 占位符关系不导入 |
| **关系重建** | `src/relation_rebuild.py` + script | ✅ | F3: curated 临床关系 9 条 (TREATS 6 + HAS_COMPLICATION 3), D4 两端解析, 自环/占位符/unresolved 隔离, 幂等 |
| **图检索** | `src/neo4j_graph.py` | ✅ | F4: Neo4jGraphRetriever（6 API）, D4 解析 + 白名单 + 参数化 + 有界 path, 只读 |
| **证据融合** | `src/evidence_fusion.py` | ✅ | F5: 纯函数融合（D4 mentions / 跨源去重 / provenance / priority 排序 / 截断 / coverage 如实 / build_fusion_prompt）, 零 LLM/DB |
| **融合查询编排** | `scripts/run_graph_query.py` | ✅ | F5: 一次 LLM generation, Neo4j 不可达降级, 复用信号链路 + ReliabilityDecision |
| **端到端对比评估** | `scripts/eval_phase6.py` | ✅ | F6: 双模式 (baseline vs Neo4j), --fresh 修复缓存吞证据, M7 +0.0714, 33 单测 |
| **Agent** | `src/agent.py` | ✅ | Phase 7 G1: MedQAAgent 7 节点 StateGraph (safety_check→neo4j_retrieve→build_prompt→generate→analyze→decide→finalize), 条件边 route_after_safety, 一次 generation 约束, F5 融合 + 5C 决策层复用, F6 cache 运行时开关, 验证 6/6; **Phase 9 P2: 加法式 conversation_context（经 invoke config，不进 AgentState）+ _append_conversation_context**, tests 42 |
| **UI** | `app/streamlit_app.py` + `app/ui_helpers.py` | ✅ | Phase 8 P1-P6: 对话 + 证据展示 + KG 可视化（pyvis 0.3.2）+ Neo4j 四态; UI 只调 MedQAAgent, 持久事件循环; **Phase 9 P0: KG 居中（networkx 布局+延迟 fit+vis.js 内联）、心理危机热线 12356 展示层校正; Phase 9 P2: build_conversation_context 多轮 Memory; Phase 9 P4: 「参考前文」提示（memory_used_hint）、首轮加载提示（_has_queried）、示例跨实体题、侧边栏「关于本系统」**, tests 179 |
| **Memory** | `app/ui_helpers.py` `build_conversation_context` | ✅ | Phase 9 P2/P3: 多轮 Memory（≤3 轮/≤600 字符/error·blocked·refusal 跳过/脱敏）；仅 LLM prompt 背景，不进 Safety/检索/证据/决策/AgentState；验证通过；**P4: memory_used_hint 展示提示（实质回答才提示）** |
| **CBLUE 数据适配** | `src/data_adapter/cblue_adapter.py` | 🔬 **实验模块（未接入生产链路）** | Phase 10-A: 独立包解析/转换/校验/Entity Linking 候选（CBLUEEntity/CBLUERelation，provenance 强制）；`scripts/cblue_prepare.py`/`cblue_validate.py`；三层隔离（external/raw/processed/cblue + 独立 working_dir）；**不触碰生产 Neo4j/entities.json/Agent/evaluation 基线**；tests 34 |
| **Reranker** | `src/retrieval/rerank.py` | 🔬 **实验评估（未接入生产链路）** | Phase 10-B: bge-reranker-base cross-encoder（CPU）+ fallback；`scripts/reranker_benchmark.py`（M1/M2/MRR/latency，零 LLM）；实验显示当前语料下每查询恰好 14 chunks，rerank 无增删空间 → 暂不接入生产；tests 16 |
| **观测模块** | `src/monitoring.py` | 🔬 **独立观测（不进入生产核心）** | Phase 10-C: request_id + JSONL（`data/logs/medqa.jsonl`）+ metrics 白名单 + sanitize/禁止清单 + 日志轮转（DEFAULT 5MB/3 备份，`_rotate_if_needed`，失败静默）；经 `app/ui_helpers.run_agent_sync` 接入（final_response 原样返回）；异常静默降级；**C3: UI 多轮+Memory 日志补验 + 轮转**；tests 24 |
| 评估指标 | `evaluation/metrics.py` | ✅ | A3-A5: M1-M7 + LLM judge (Phase 5A); B5: M8-M12 (Phase 5B) |
| 评估执行器 | `evaluation/runner.py` | ✅ | A4-A5: 单模式评估 (28 题); **C3: Step E5 决策层集成 + --no-decision-layer (Phase 5C)** |
| 模式对比器 | `evaluation/mode_comparator.py` | ✅ | A6: 4 模式 × 28 题对比 |
| 评估 CLI | `scripts/eval_retrieval.py` | ✅ | A7: --full / --compare-modes / --refusal-only / --mode |
| Phase 5B 报告 | `scripts/eval_phase5b.py` | ✅ | B6: 完整评估 + phase5b_report.json (Phase 5B) |
| 引用提取器 | `evaluation/citation_extractor.py` | ✅ | B3: 结构化引用提取 (Phase 5B) |
| 引用验证器 | `evaluation/citation_verifier.py` | ✅ | B3: 三级追溯验证 (Phase 5B) |
| 不确定性信号 | `evaluation/uncertainty_signals.py` | ✅ | B4: 11 确定性信号提取 (Phase 5B, 供 5C 决策) |
| **可靠性决策** | `evaluation/reliability_decision.py` | ✅ | C1: R1-R9 决策层 (allow/revise/refuse), 纯函数零 LLM (Phase 5C) |
| 决策层单测 | `evaluation/test_reliability_decision.py` | ✅ | C2: 36 单测, 28 题回归 M7=0.9286 (Phase 5C) |
| Phase 5C 报告 | `scripts/eval_phase5c.py` | ✅ | C4: 完整评估 + phase5c_report.json (含 decision_layer_summary, Phase 5C) |

---

## 4. 为什么选择 LightRAG

### 4.1 决策背景

项目进行了 6 个候选项目的全面调研：

| 候选项目 | 定位 | 匹配度 |
|----------|------|:--:|
| **LightRAG** | 通用 Graph+Vector RAG 框架 | **8/10** |
| neo4j-graphrag-python | Neo4j 官方 GraphRAG SDK | 7/10 |
| QASystemOnMedicalKG | 中文医疗 KG 问答系统 | 6/10 |
| Neo4j LLM Graph Builder | 全栈 KG 构建应用 | 5/10 |
| Medical-Graph-RAG | 医学 GraphRAG (ACL 2025) | 4/10 |
| Microsoft GraphRAG | 端到端 GraphRAG | 4/10 |

### 4.2 选择 LightRAG 的核心原因

```
1. 检索内核最成熟
   ├── 5 种检索模式: naive / local / global / hybrid / mix
   ├── Graph + Vector 原生混合 (不是后拼接)
   └── round-robin 融合 + 去重 + token 截断

2. 技术栈完美匹配
   ├── Neo4j 后端: ✅ (支持, 后续切换)
   ├── 向量后端: NanoVectorDB (长期保留；不迁移 ChromaDB)
   ├── bge-m3 Embedding: ✅ (原生支持)
   ├── DeepSeek LLM: ✅ (OpenAI 兼容接口)
   └── Windows 兼容: ✅ (pip install 即可)

3. 工程优势
   ├── 增量更新: 添加文档不重建索引
   ├── LLM 缓存: 相同 prompt 不重复调用 (省钱)
   ├── 模块化: 存储 / LLM / Embedding 均可独立替换
   └── 资源友好: 4GB RAM + CPU 可运行

4. 社区活跃
   ├── 36,000+ GitHub Stars
   ├── MIT License (无商用限制)
   ├── 持续更新 (2026年仍在活跃开发)
   └── 完善的文档和示例

5. MVP 适配
   ├── 默认文件存储 (零配置启动)
   ├── NetworkX + NanoVectorDB (无需额外安装数据库)
   ├── 图迁移到 Neo4j；向量长期使用 NanoVectorDB
   └── pip install lightrag-hku 一行安装
```

### 4.3 LightRAG 在本项目中的角色

```
LightRAG = 检索内核 (不做 Agent, 不做 UI)

本项目:
  ├── LightRAG 负责: 文档索引 + 实体抽取 + 关系抽取 + 5种检索模式 + LLM调用
  ├── 自建 LangGraph 负责: Agent 工作流编排 (意图判断 → 路由)
  └── 自建 Streamlit 负责: Web UI (对话界面 + 引用展示)
```

---

## 5. 为什么不用 Microsoft GraphRAG

### 5.1 对比分析

| 维度 | LightRAG | Microsoft GraphRAG | 本项目偏好 |
|------|----------|-------------------|:--:|
| **索引速度** | 快 (无需社区检测) | 慢 (Leiden 社区检测) | LightRAG |
| **API 调用量** | 低 (每文档 ~10次) | 极高 (数百次/文档) | LightRAG |
| **Token 消耗** | 低 | $6-7 索引一本3万字书 | LightRAG |
| **增量更新** | ✅ 支持 | ❌ 需全量重建 | LightRAG |
| **存储后端** | 10+ 后端可选 | 基于文件 (Parquet/CSV) | LightRAG |
| **部署复杂度** | pip install | 复杂配置 | LightRAG |
| **硬件要求** | CPU 可运行 | GPU 推荐 | LightRAG |
| **Windows兼容** | ✅ | ⚠️ | LightRAG |
| **中文支持** | ✅ | ⚠️ 英文优化 | LightRAG |
| **社区摘要** | ❌ 不生成 | ✅ Leiden + 层次化摘要 | GraphRAG |
| **全局推理** | 中等 (global mode) | 强 (community reports) | 本项目够用 |

### 5.2 MS GraphRAG 不适合本项目的具体原因

```
1. 资源消耗与硬件不匹配
   ├── 测试环境: RTX 5060 8GB + 16GB RAM
   ├── GraphRAG 需求: 强烈推荐 GPU + 大内存
   └── 索引 32K 字书籍需 $6-7 token 费用 (GPT-4o)
       → 构建医疗知识库将产生巨大 API 开销

2. 更新机制不适合迭代开发
   ├── GraphRAG: 全量重建 (新数据 → 重新跑整个 pipeline)
   ├── LightRAG: 增量更新 (新文档 → 合并到现有图)
   └── MVP 阶段需频繁添加/调整医疗数据 → 全量重建不可接受

3. 部署复杂度影响快速验证
   ├── GraphRAG: yaml 配置 → 多阶段 pipeline → CLI 运行
   ├── LightRAG: pip install → Python API → 3行代码运行
   └── 本项目目标"先跑通再完善" → LightRAG 明显更适合

4. 中文医疗场景未优化
   ├── GraphRAG: 英文实体抽取优化, 中文效果未经验证
   ├── LightRAG: LLM 驱动的抽取, 中英文均可
   └── 已有 bge-small-zh-v1.5 中文 Embedding 配合

5. 存储架构限制
   ├── GraphRAG: 输出为 Parquet/CSV 文件 (不是图数据库)
   ├── LightRAG: 支持 Neo4j 原生图数据库
   └── 本项目需 Neo4j 做知识图谱可视化 → LightRAG 直接支持
```

### 5.3 但 MS GraphRAG 并非被完全放弃

```
MS GraphRAG 的社区检测和层次化摘要思路值得借鉴:

- "Global Search" 的 Map-Reduce 模式
  → 后续可在 Neo4j 中实现社区检测 (GDS 库)
  → 不通过 GraphRAG 框架，而是直接在图数据库中实现

- "DRIFT Search" 的迭代精炼思路
  → 可参考用于 LangGraph Agent 的多轮检索设计

结论: GraphRAG 的思想可以参考, 但框架本身不适合作为底座
```

---

## 6. v1 架构演进路线

```
Phase 1-3 (当前)               Phase 4-5                    Phase 7-8
    MVP + 工程化                  生产存储                     完整系统

┌──────────────┐         ┌──────────────┐           ┌──────────────┐
│  LightRAG    │         │  LightRAG    │           │  LightRAG    │
│  + NetworkX  │   →     │  + Neo4j     │    →      │  + Neo4j     │
│  + NanoVDB   │         │  + NanoVDB   │           │  + NanoVDB   │
│  + src/*.py  │         │  + src/*.py  │           │  + LangGraph │
│  + metadata  │         │  + metadata  │           │  + Streamlit │
└──────────────┘         └──────────────┘           └──────────────┘
 模块化 + 工程化           模块化 + 持久化              完整应用系统
```

| 阶段 | 图存储 | 向量存储 | Pipeline | Agent | UI | 代码结构 |
|------|--------|----------|----------|-------|----|----------|
| Phase 1-3 (MVP) | NetworkX | NanoVectorDB | ❌ | ❌ | ❌ | 模块化 src/ |
| Phase 4 | NetworkX | NanoVectorDB | ✅ Pipeline | ❌ | ❌ | + src/pipeline/ |
| Phase 5-6 | NetworkX→Neo4j | NanoVectorDB | ✅ Pipeline | ❌ | ❌ | + 检索评估 |
| Phase 7 | Neo4j | NanoVectorDB | ✅ Pipeline | ✅ LangGraph | ❌ | + Agent 工作流 (src/agent.py) |
| Phase 8 | Neo4j | NanoVectorDB | ✅ Pipeline | ✅ LangGraph | ✅ Streamlit | + Web UI (app/) + KG 可视化 |
| Phase 9 | Neo4j | NanoVectorDB | ✅ Pipeline | ✅ LangGraph | ✅ Streamlit | + 多轮对话 Memory + KG 可视化增强（内联 vis.js、确定性布局居中）+ UI 打磨（「参考前文」提示/首轮加载/关于本系统） |
| Phase 10 / v2 | Neo4j | NanoVectorDB | ✅ Pipeline | ✅ LangGraph | ✅ Next.js + FastAPI | + SSE + MCP/工具轨迹 + 语音 + 本地 OCR + CI |

---

## 7. 关键设计决策

| 决策 | 说明 |
|------|------|
| **底座选型** | LightRAG — 检索内核最成熟、增量更新、资源友好 |
| **存储渐进式** | 图存储迁移到 Neo4j；向量长期保留 NanoVectorDB（ChromaDB 路线已放弃） |
| **LLM 云端优先** | DeepSeek API (v4-flash) — 不占本地资源、中文好、便宜 |
| **Embedding 本地优先** | bge-small-zh-v1.5 — 94MB、512d、CPU可运行 |
| **Agent 自建** | LangGraph — 任何框架都缺Agent，统一自建方案 |
| **UI 自建** | v1 Streamlit 保留；v2 使用 Next.js + TypeScript + FastAPI SSE |
| **数据格式标准化** | Markdown + YAML frontmatter — 人机可读、元数据可追溯 |
| **Neo4j 离线导出** | 先 Cypher 后连接 — 降低环境复杂度 |
| **先跑通再优化** | 每阶段产出可运行代码，不过度工程化 |

---

## 变更日志

| 日期 | 变更 |
|------|------|
| 2026-07-25 | v0.1 — 初始架构文档（MVP，LightRAG 底座） |
| 2026-07-25 | v0.3 — 数据工程化层（`data/` 结构化 + 元数据追溯） |
| 2026-07-26 | v0.4 — 数据管道 Pipeline 层（Adapter→Transformer→Validator→Writer），移除 ChromaDB 路线 |
| 2026-08-12 | v0.5 — 评估框架模块（`evaluation/runner.py` / `mode_comparator.py` / `eval_retrieval.py`） |
| 2026-08-12 | v0.6 — 安全拦截层：SafetyChecker 接入 query flow，分层 system_prompt（BLOCKED / CAUTION+RESTRICTED / SAFE） |
| 2026-08-12 | v0.7 — 引用分析：citation_extractor（结构化提取）+ citation_verifier（三级追溯） |
| 2026-08-12 | v0.8 — 不确定性信号：uncertainty_signals（11 个确定性信号） |
| 2026-08-12 | v0.9 — 新指标 M8-M12：uncertainty_score / citation_quality / safety_signal_presence / combined_reliability |
| 2026-08-13 | v1.0 — Phase 5B 完整评估 |
| 2026-08-13 | v1.1 — 可靠性决策层 reliability_decision.py（R1-R9）+ 36 单测，runner Step E5 集成（28 题 M7=0.9286 ON / 0.8214 OFF） |
| 2026-08-13 | v1.2 — Phase 5C 完整评估（28/28，M7=0.9286，decision 分布 refuse=2 / revise=7 / allow=19） |
| 2026-08-16 | v1.3 — Neo4j Community 5.26 容器（docker-compose，认证 .env 注入）+ Neo4jConnection + Schema bootstrap（幂等） |
| 2026-08-16 | v1.4 — 图数据导入（graphml 原始层 + curated 临床层，参数化 UNWIND 幂等） |
| 2026-08-16 | v1.5 — curated 临床关系重建（TREATS / HAS_COMPLICATION，D4 两端解析，幂等） |
| 2026-08-16 | v1.6 — 图检索器 Neo4jGraphRetriever（6 API，D4 解析 + 白名单 + 参数化 + 有界 path，DB 只读） |
| 2026-08-16 | v1.7 — 证据融合 evidence_fusion.py（纯函数）+ run_graph_query 编排（一次 LLM generation） |
| 2026-08-17 | v1.8 — 端到端对比评估（双模式 baseline vs Neo4j，M7 +0.0714） |
| 2026-08-17 | v1.9 — LangGraph Agent 工作流 src/agent.py（MedQAAgent 7 节点 StateGraph，验证 6/6） |
| 2026-08-17 | v2.0 — Streamlit Web UI（对话 / 证据展示 / KG 可视化）+ 持久事件循环修复 |
| 2026-08-22 | v2.1 — KG 图谱居中（networkx 确定性布局 + vis.js 内联零 CDN）+ 心理危机热线展示校正 + 多轮对话 Memory（UI history → conversation_context → prompt 背景，经 config 不进 AgentState） |
| 2026-08-25 | v2.2 — UI 打磨：「参考前文」提示、首轮加载提示（10-40s 冷启动）、示例跨实体题、侧边栏「关于本系统」 |
| 2026-08-25 | v2.3 — CBLUE 独立数据适配管道（src/data_adapter，三层隔离，Entity Linking 候选；不集成生产链路） |
| 2026-08-25 | v2.4 — Reranker 实验评估（src/retrieval/rerank.py，实验阶段未接入生产）+ 日志监控模块（request_id + JSONL + metrics 白名单 + 脱敏） |
| 2026-08-26 | v2.5 — 日志轮转（src/monitoring.py `_rotate_if_needed`，5MB/3 备份，失败静默）+ UI 多轮 + Memory 日志补验 |
| 2026-10-19 | v2.6 — Next.js 16 证据工作台 + FastAPI SSE + MCP 工具/轨迹 + 语音 + 本地 OCR + CI |
| 2026-11-11 | v2.7 — AI 识图 + 三层拒答与回答安全策略；v1 截图仅保留在 v1 tag |
