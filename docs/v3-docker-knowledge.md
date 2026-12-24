# V3 综合知识图谱 Docker

2026-12-25首次运行准备验证：同一本地镜像在全新测试卷恢复810节点/983关系，93条活动事实全部可追溯，旧医学查询通过；测试资源已清理。日常卷1376/2389包含历史归档，两者分别报告。[安装步骤](v3-installation.md)、[恢复记录](../evaluation/v3-release-fresh-graph.json)。

旧医学图谱与 V3 综合图谱可以同时运行。新图谱保存当前项目的医疗索引图、人工整理实体关系和家庭健康事实。通用问题通过模型回答，后续经过审核的新知识可继续加入版本包。

| 项目 | 原医学环境 | V3 综合环境 |
| --- | --- | --- |
| Docker 项目 | 现有原项目 | medqa-v3-knowledge |
| 镜像 | neo4j:5.26-community | medqa/neo4j-v3-knowledge:2026-12-24 |
| 容器 | medqa-neo4j | medqa-v3-neo4j |
| 网页 | 7474 | 17474，仅本机 |
| Bolt | 7687 | 17687，仅本机 |
| 数据卷 | 现有原项目数据卷 | medqa-v3-knowledge_graph-data |
| 日志卷 | 现有环境 | medqa-v3-knowledge_graph-logs |

新镜像带有可重建的 Cypher 知识包。每次启动按指纹校验，应用幂等导入，并把完整导入事务提交后才标记健康。停止和重建容器时，专属数据卷继续保存数据。图谱更新需重新生成知识包并重建镜像。知识包内旧版本事实会保留归档，活动版本决定当前供证范围。

## 本机已配置

日常工作区D:/Coding/MedQA-GitHub的v3已集成扩容；独立开发树D:/Coding/MedQA-v3-knowledge-expansion继续保留。日常start_v3.ps1自动启动综合图，API内覆盖连接17687并使用lightrag_cache_v3，不改原.env。私有.env.v3-knowledge.local不入Git，Neo4j用户neo4j。完整命令见[运行维护](v3-family-operations.md)。

打开[新图谱Browser](http://localhost:17474)，Bolt为bolt://localhost:17687，日常应用http://127.0.0.1:3000。使用综合图时Docker需保持运行，日常脚本会拉起它；停止API/Web不停止图容器。旧图7474/7687独立保留。

启动图谱。

~~~powershell
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml up -d --wait
~~~

停止图谱。

~~~powershell
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml stop
~~~

查看状态。

~~~powershell
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml ps
~~~

## 首次准备或更新

在项目 Python 环境运行以下命令。graphml 指向已经建立的项目医疗索引。编译仅读取现有文件，导入过程无需调用模型。

~~~powershell
python -m scripts.prepare_v3_graph_image --graphml D:/Coding/MedQA-GitHub/lightrag_cache/graph_chunk_entity_relation.graphml
~~~

首次使用时创建私有 .env.v3-knowledge.local，设置 MEDQA_V3_GRAPH_PASSWORD 为独立密码，可选 MEDQA_V3_HTTP_PORT=17474 和 MEDQA_V3_BOLT_PORT=17687。然后构建启动。

~~~powershell
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml up -d --build --wait
~~~

编译输入、种子和清单保存在 deploy/graph-v3/seed，沿用本地知识索引的非公开范围。镜像已包含这些知识，运行时使用镜像和专属卷。镜像推送或公开分发需按项目来源条款逐项审核。研究数据集与其它工作区不参与构建。

## 本轮验收

最新第十六批新增21事实，家庭93活动事实、官方32专题/99摘录，独立镜像已更新healthy。持久卷1376节点2389关系含归档，Fact/Quote各373、Passage86/SourceDocument22，旧医学图394/431保持。21条新事实逐项进入真实图、生成输入/最终证据，日常页面实测通过；[本批范围和失败](v3-batch16-practical.md)、[最终图核查](../evaluation/v3-practical-docker-final-batch16.json)。下文之前规模为历史。

第十五批当前72条活动家庭事实（22专题），全部官方文档24专题/78摘录。独立镜像已重建，持久卷949节点/1438关系，含187个Fact/Quote、67个Passage/17个SourceDocument；总量含归档。医学380/422与14/9保持，旧库394/431。72/72事实回查原句并进入Agent输入/证据数据，另有日常真实模型/浏览器验收，见[本批报告](v3-batch15-family.md)和[图核查](../evaluation/v3-family-docker-final-batch15.json)。下文为历史计数。

第十四批已将饮食营养/食品安全28条新事实编译进同一独立V3镜像并实际重建。当前9个家庭专题/34条活动事实，持久卷573节点/697关系（含历史归档），原医学容器仍394/431。强制重建后版本、计数和34条原句追溯一致。镜像标签和端口沿用本说明；[本批结果](v3-batch14-nutrition.md)与[重建核查](../evaluation/v3-nutrition-docker-recreated.json)为最新依据，下文为历史验收。

第十三批更新成人专题的匹配/人群元数据后已重建镜像，活动家庭事实仍 6 条。保留历史发布的当前持久卷为 437 节点/498 关系，下方 424/467 是首批新卷验收数。新运行检查见[当前图核验](../evaluation/v3-docker-graph-batch13.json)，完整网页/模型检查见[第十三批报告](v3-batch13-review.md)。

2026-12-24 本机已实际构建并启动。知识包包含原索引 380 个 Entity/422 条 RELATED_TO、9 个 Disease/5 个 Drug/9 条临床关系，以及家庭健康 6 个 Fact、6 个 Quote、5 个 Passage、2 个 SourceDocument。全库共 424 个节点、467 条关系（包括来源链和知识包记录）。核验脚本检查旧医学查询、新专题别名和全部 6 条原句追溯。

~~~powershell
python -m scripts.verify_v3_graph --output evaluation/local-v3-graph-check.json
~~~

核验脚本自动读取私有 .env.v3-knowledge.local，也支持进程环境中的 MEDQA_V3_GRAPH_PASSWORD。脚本仅查询，不修改图谱。

本轮原库观测到 394 个节点和 431 条关系。新容器经重建后按相同指纹恢复和幂等导入，验收结果记录于 [初次查询](../evaluation/v3-docker-graph-initial.json) 及 [重建核查](../evaluation/v3-docker-graph-acceptance.json)。

本次验证使用实际 Docker Neo4j，Agent 端只替代生成函数以检查输入，未额外调用付费模型。首次启动脚本用了 Cypher Shell 不支持的认证环境变量名，已改为 NEO4J_USERNAME/NEO4J_PASSWORD 后构建、启动和重建通过。历史测试对全库固定为 394/431 的断言改为核对医学层数量，适用于原库和扩容库。部署和图谱相关 59 项测试通过，无跳过，新增脚本 Ruff 与严格类型检查通过。原有医学层的质量限制仍适用，历史来源关系的语义或专业审核未在本批升级。
