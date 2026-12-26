<div align="center">

# MedQA · 医疗知识图谱与 RAG 问答系统

**读懂健康知识，逐句核对原文，带着出处继续问。**

[![MedQA CI](https://github.com/constantine070711/MedQA-KG-RAG/actions/workflows/v2-ci.yml/badge.svg?branch=main)](https://github.com/constantine070711/MedQA-KG-RAG/actions/workflows/v2-ci.yml)
![Python](https://img.shields.io/badge/Python-3.11-3674A5)
![Next.js](https://img.shields.io/badge/Next.js-16-171717)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE-00897B)
![Neo4j](https://img.shields.io/badge/Neo4j-Graph-2367A2)
[![License](https://img.shields.io/badge/Code-MIT-6455CF)](LICENSE)

[安装指南](docs/v3-installation.md) · [操作示例](docs/v3-demo-guide.md) · [系统架构](ARCHITECTURE.md) · [工程评测](docs/v3-engineering-acceptance.md) · [全部文档](docs/README.md)

</div>

![MedQA v3 首页，提供提问、核实说法、识别图片和家庭健康示例](docs/images/v3/home.png)

食品包装上写的是钠，怎么换算成盐？高血压和脑卒中有什么关系？MedQA 把这类问题的通俗解释、原文片段和适用条件放在同一个页面。你可以选中一句说明，查看出处、存为摘记，再追问它适用于哪些人。

> [!IMPORTANT]
> MedQA 用于学习和查阅健康知识，不能替代医生诊断、处方或急救。检索到来源后，仍需核对原文是否支持这句话，以及它是否适用于个人情况。遇到紧急情况请立即联系当地急救服务。

## 从一个问题开始

### 01　对照原文

问 **“盐和钠的质量怎么换算？”** 打开第一条说明下的「对照原文」，可以看到国家食品安全风险评估中心的原句和来源链接。换算前要统一质量单位，不能直接把标签上的钠毫克数当作食盐克数。

![盐钠换算说明与原文对照，包含摘记、追问和来源入口](docs/images/v3/quote.png)

### 02　沿着关系查资料

问 **“高血压和脑卒中有什么关系？”** 在「本题资料」中切换证据、图谱和引用。图谱帮助定位相关概念，风险关系还需回到原文核对。图中的连线和检索数量都不能预测个人患病风险。

![高血压与脑卒中示例，左侧为分条解释，右侧为本次检索的知识图谱](docs/images/v3/graph.png)

### 03　继续问，或带着问题去咨询

| 想做什么 | 在 v3 中怎么做 |
| --- | --- |
| 追问某一句 | 选择「追问这句」，补充条件。切换问题时，各自的草稿和引用分别保留。 |
| 留下有用的说明 | 选择「摘记」，保留出处与适用范围，随时回到原句。刷新或清空会话后摘记消失。 |
| 看懂药盒或化验单 | 先遮挡个人信息，使用浏览器本地识别并校对文字。主动选择云端识图会把图片发送到配置的模型服务。 |
| 准备就医或咨询药师 | 从已完成的回答整理沟通清单，补充情况和待确认问题，复制后带去咨询。 |

请勿输入可识别个人身份的健康信息。发送问题后，服务端和模型提供方可能按各自配置处理请求与日志。

## 快速上手

已验证的本地环境为 **Windows、Python 3.11、Node.js 24 和 Docker Desktop（Linux 容器）**。建议首次运行时打开[完整安装指南](docs/v3-installation.md)，按顺序准备以下三项。

1. **安装源码和依赖**

   ```powershell
   git clone https://github.com/constantine070711/MedQA-KG-RAG.git MedQA
   cd MedQA
   py -3.11 -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements-api.txt -c constraints-v3-windows-py311.txt
   Copy-Item .env.example .env
   Copy-Item .env.v3-knowledge.example .env.v3-knowledge.local
   npm.cmd --prefix web ci
   ```

2. **准备运行资源**　配置模型接口、密钥和独立图密码，放置本地 [BGE 中文嵌入模型](https://huggingface.co/BAAI/bge-small-zh-v1.5)。按[安装指南](docs/v3-installation.md)导入有权使用的索引，或由项目文档重建索引，再编译知识包、构建 Neo4j 镜像并核验图谱。首次建索引会调用模型，可能产生费用。

3. **启动应用**　确保 Docker 正在运行。在仓库根目录执行以下命令。

   ```powershell
   .\scripts\start_v3.ps1 -Build
   ```

   打开 [Web 工作台](http://127.0.0.1:3000) 或查看 [API 健康状态](http://127.0.0.1:8000/api/health)。首次医学问答可能需要等待模型加载。日常启动可省略 `-Build`，运行 `.\scripts\stop_v3.ps1` 停止 API 和 Web，图容器会继续运行。

## 回答是怎样生成的

```mermaid
flowchart TD
    Q[Next.js 工作台] --> A[FastAPI · 安全检查与问题分流]
    A -->|紧急情况| E[优先显示求助信息]
    A -->|医疗与家庭健康| K[专题与知识检索]
    A -->|日常通用问题| G[通用回答]
    K --> D[LightRAG 文档片段]
    K --> N[Neo4j 实体与关系]
    K --> T[专题说明与原句]
    D --> F[融合相关资料并生成回答]
    N --> F
    T --> F
    G --> S[回答安全检查与依据提示]
    F --> S
    S --> R[当前问题的回答与可查资料]
    E --> R
```

图中展示主要路径。混合问题可以同时包含健康知识和通用解释。LangGraph 组织处理步骤，SSE 传递阶段事件和回答内容。机器原文支持核验默认关闭。详见[系统架构](ARCHITECTURE.md)和[回答资料与适用范围](docs/v3-answer-reference.md)。

## 知识覆盖与评测

当前收录 **32 个官方来源专题、99 条摘录**，其中家庭健康部分有 30 个专题、93 条活动事实。人工整理的医学核心覆盖 9 种疾病和 5 种药物。可查阅[数据来源与许可](data/SOURCES.md)和[知识维护流程](docs/v3-family-operations.md)。

在同一组 12 道开发题上，我们检查目标原文是否出现在限定的返回结果中，以及它排在什么位置。平均倒数排名（MRR）越高，表示目标原文通常越靠前。

| 检索配置 | 找到目标原文 | MRR |
| --- | ---: | ---: |
| 原医学路径 | 0 / 12 | 0.000 |
| 扩充文档 | 10 / 12 | 0.390 |
| 扩充文档 + 图谱 | 10 / 12 | 0.390 |
| 扩充文档 + 图谱 + 分流排序 | **12 / 12** | **0.933** |

这组开发题上，单独加入图谱没有改善原文排名，加入分流排序后才观察到提升。样本量小，指标只衡量检索表现，无法推断医学准确率或临床效果。[查看实验设计、失败记录与限制](docs/v3-engineering-acceptance.md)

## 版本与贡献

| 分支 | 适合查看的内容 |
| --- | --- |
| [main](https://github.com/constantine070711/MedQA-KG-RAG/tree/main) · [v3](https://github.com/constantine070711/MedQA-KG-RAG/tree/v3) | 家庭健康专题、逐句核对、摘记与追问、独立知识图谱 |
| [v2](https://github.com/constantine070711/MedQA-KG-RAG/tree/v2) | Next.js 证据工作台、FastAPI、SSE 与 MCP 工具 |
| [v1](https://github.com/constantine070711/MedQA-KG-RAG/tree/v1) | Streamlit 界面与早期图谱融合问答 |

欢迎提交 Issue 或 Pull Request。请用虚构示例说明复现步骤，避免附上患者信息、密钥或私有日志。开发前可查阅[本地开发说明](docs/v3-local-development.md)和[更新记录](CHANGELOG.md)。

<div align="center">

**西安工业大学 · 知衡医匠**

[MIT 源码许可](LICENSE) · [第三方数据使用说明](data/SOURCES.md)

</div>
