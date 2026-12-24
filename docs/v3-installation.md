# V3 首次安装与运行

适用于家庭健康与通用辅助开发版。Windows PowerShell 为本批验证平台；Python 3.11、Node 24/npm、Docker Desktop Linux 容器。公开源码与运行知识资产分别准备。日常使用综合图时 Docker 必须持续运行。

## 交付内容

| 内容 | 获取与范围 |
| --- | --- |
| 源码、前端锁文件、专题 JSON、配置模板 | v3 Git 分支；按仓库许可证及各文件来源说明使用 |
| API 密钥与图密码 | 使用者自行配置，不随源码交付 |
| bge-small-zh-v1.5 模型 | 自行从模型发布方获取并核对许可证，保存到 models/bge-small-zh-v1.5 |
| LightRAG 索引 | 从自己有权使用的索引复制，或从项目原文重新建立；不含聊天响应缓存 |
| Neo4j 知识镜像 | 本机构建；包含第三方摘录和派生数据，公开分发前逐项审核 data/SOURCES.md，不能只套用源码许可证 |

当前没有无需配置的公共镜像、离线整包或正式发布标签。不要将私有 .env、索引、图种子和 Docker 数据卷直接打包公开。

## 获取源码与安装依赖

```powershell
git clone --branch v3 https://github.com/constantine070711/MedQA-KG-RAG.git MedQA
cd MedQA
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements-api.txt -c constraints-v3-windows-py311.txt
Copy-Item .env.example .env
Copy-Item .env.v3-knowledge.example .env.v3-knowledge.local
cd web
npm ci
cd ..
```

编辑 .env 的模型 Key、Base URL 和模型名；编辑 .env.v3-knowledge.local 使用独立图密码。不要提交这些文件。机器核验默认关闭；可选视觉、语音功能需要额外资源，并非本批首次安装验收范围。requirements-api.txt 是 API 必需依赖，旧 Streamlit 入口另需 requirements.txt。

constraints-v3-windows-py311.txt 固定当前Windows/Python3.11运行依赖闭包，避免首次安装自动漂移到未经验证的新主版本；包含Windows专属依赖，不能直接用于Linux容器。不是带哈希的跨平台锁文件；其他平台按requirements-api.txt单独安装并验证。

## 准备独立索引：二选一

已有本项目、同嵌入模型/维度的合法索引时，先停止写入该索引的程序，再执行下例；目标 lightrag_cache_v3 必须不存在。工具检查11个索引存储、JSON与GraphML结构，只复制索引，不复制模型响应历史、备份或日志。索引可能包含原文，仍需使用权限。

```powershell
.\venv\Scripts\python.exe -m scripts.prepare_v3_install cache --from D:/your-authorized-index
```

无现成索引时，从 data/raw 中已核对来源的项目文档创建。先确保模型目录就绪、Key有效和 lightrag_cache_v3 不存在，再执行：

```powershell
.\venv\Scripts\python.exe scripts/index_docs.py --cache-dir lightrag_cache_v3
```

首次索引会联网调用模型并产生费用，结果不保证与已有索引逐字一致。命令只设置独立目录；不要添加 --clear，不要运行旧版 docker-compose.yml 的 init profile。家庭官方专题由独立专题加载器提供，知识编译器会把当前活动家庭事实一起编译，不依赖论文工作区。

## 编译、构建与验证图谱

```powershell
.\venv\Scripts\python.exe -m scripts.prepare_v3_graph_image --graphml ./lightrag_cache_v3/graph_chunk_entity_relation.graphml
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml up -d --build --wait --wait-timeout 240
.\venv\Scripts\python.exe -m scripts.prepare_v3_install check
.\venv\Scripts\python.exe -m scripts.verify_v3_graph --port 17687
```

prepare_v3_install check 只核查本地前置条件，不证明密钥可用、模型能加载或图已连通；verify_v3_graph 只读检查真实连接、旧医学查询和全部活动家庭事实来源链。索引重新抽取后，医学 Entity 数可变化，应以本次包清单为准。疾病9、药物5是当前人工核心基线。

默认容器名 medqa-v3-neo4j、端口17474/17687、独立卷，旧医学7474/7687保留。脚本面向一套日常V3；多人/多工作树验证必须另用容器名、端口与新卷，不能仅切换工作目录后运行同名 Compose。

## 日常启动与停止

```powershell
.\scripts\start_v3.ps1 -Build
# 浏览 http://127.0.0.1:3000，API http://127.0.0.1:8000/api/health
.\scripts\stop_v3.ps1
```

后续启动可省略 -Build。源码改动未提交时构建标记不随 HEAD 改变，应显式 -Build。API/Web停止后图容器继续运行；需要时用同一 Compose 文件 stop。避免 down -v，它会删除图数据卷。

## 故障处理与回退

| 现象 | 核查与处理 |
| --- | --- |
| check 返回1 | 按 false 项补齐资源；不会打印密码和Key |
| 图不健康 | docker logs medqa-v3-neo4j；核查种子校验、密码、内存、端口；不要输出完整 compose config 中的密码 |
| 图来源版本不符 | 用当前分支与索引重新编译并重建镜像，等待健康后再只读验证 |
| 首次医学回答慢 | 首加载本机仍约25–30秒；查看 data/logs/v3-api.err.log，区分加载、排队、网络超时；保留错误记录 |
| 无图或无依据 | 检查证据面板是否明确缺失；不能将模型自由回答当成图谱已命中 |
| 启动端口被占用 | 脚本保留现有进程；换空闲API/Web端口或停止自己持有的实例 |
| 模型下载/联网失败 | 核查模型目录和发布方网络；不关闭TLS验证，离线演示用已留存截图并注明录制 |

更新前记录 Git 提交、镜像ID/包指纹、家庭版本和缓存快照，停止写入后保存索引及图备份。回退时同时恢复匹配的源码、索引、镜像和备份卷；只切源码或只改标签不保证来源版本一致。当前图保留归档，历史节点数不等于活动知识规模。备份与恢复说明见[运行治理](v3-family-operations.md)。

本批实际新环境检查和未执行项见[发布准备记录](v3-release-readiness.md)。
