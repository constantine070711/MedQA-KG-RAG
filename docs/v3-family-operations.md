# V3 家庭知识维护、日常启动与匿名评价

首次准备请先按[新安装说明](v3-installation.md)完成独立缓存和知识镜像，再使用下方日常命令。匿名评价及普通用户测试按用户要求暂停，以下入口仅保留，不自动启动。

对应[第十五批](v3-batch15-family.md)。首次使用需项目venv、前端依赖、模型配置、自己的医学索引及私有图密码。仅操作本项目V3，保留旧医学容器和缓存。

## 日常使用

在项目根目录PowerShell运行：

~~~powershell
pwsh -File scripts/start_v3.ps1
~~~

访问[MedQA](http://127.0.0.1:3000)，API8000，综合图Browser17474/Bolt17687。脚本启动独立Docker、按源码版本构建前端、检查服务就绪。端口占用则保留已有进程并退出。API内使用私有.env.v3-knowledge.local和专属lightrag_cache_v3，原.env无需改写。首次专属缓存从自己的既有lightrag_cache复制。不要从不明索引导入。

~~~powershell
pwsh -File scripts/stop_v3.ps1
~~~

停止记录中的本工作区API/Web及身份一致的Python子进程，检查入口、父子关系与创建时间，保留Docker和其他进程。本地日志在data/logs。图服务在问答使用时需要Docker运行；关闭界面不自动停止数据库，下次日常启动脚本会拉起新图。镜像封装图数据库和知识种子，API/Web/模型仍分别运行。[独立图说明](v3-docker-knowledge.md)含构建和停止图服务命令。

## 来源、撤回和冲突

~~~powershell
venv/Scripts/python.exe -m scripts.manage_knowledge inspect --output output/package-inspect.json
venv/Scripts/python.exe -m scripts.manage_knowledge check-sources --output output/source-update.json
~~~

使用新输出路径。原句重复只是审核候选，不同人群不能直接合并。巡检只报告HTTP、页面指纹、原句和日期提示，不自动批准、更新版本或判断医学冲突。

下列为会修改治理文件的命令格式示例，实际执行必须使用真实发现、理由和操作者，不能为演示写入虚假冲突：

~~~powershell
venv/Scripts/python.exe -m scripts.manage_knowledge needs_review --target WAT-01 --actor operator-id --reason "来源变化待复核"
venv/Scripts/python.exe -m scripts.manage_knowledge withdrawn --target WAT-01 --actor operator-id --reason "实际撤回依据"
venv/Scripts/python.exe -m scripts.manage_knowledge open-conflict --target conflict-id --fact-ids WAT-02 WAT-03 --actor operator-id --reason "实际发现的条件冲突"
venv/Scripts/python.exe -m scripts.manage_knowledge resolve-conflict --target conflict-id --actor operator-id --reason "处理结论和依据"
venv/Scripts/python.exe -m scripts.manage_knowledge active --target WAT-01 --actor operator-id --reason "重新审核的依据"
~~~

target也可指定知识包中完整来源URL。状态文件data/topics/knowledge-governance.json保留历史；开放冲突暂停关联事实。状态对文档、关系注册、家庭图生效，审核状态不等于专业签字或个人适用。应用有缓存，更新后必须重新编译、重建图包并重启：

~~~powershell
venv/Scripts/python.exe -m scripts.prepare_v3_graph_image --graphml lightrag_cache/graph_chunk_entity_relation.graphml
docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml up -d --build --wait
venv/Scripts/python.exe -m scripts.verify_v3_graph --output output/graph-check.json
pwsh -File scripts/stop_v3.ps1
pwsh -File scripts/start_v3.ps1 -Build
~~~

资料/治理变更一起纳入Git，核对网页、位置、日期、适用条件、授权、指纹，禁止模型补造。回退在独立分支/worktree恢复同一既有提交的代码/来源/治理，重新编译镜像并启动配套应用，保护他人改动。归档版本保留；仅回退数据库而未对齐资料会停止供图。治理实验应使用临时17698实例，不能对旧医学图演练撤回。

## 匿名专业和用户评价

本地output/review-family-final-batch15/review.html包含4题8个实际回答，随机编号且映射key单独保存；不把key交评分者。当前真人0。页面不上传，评价结果下载JSON，由项目负责人本地整理。使用匿名编号，不填身份、联系方式或患者信息；专业身份自报，不自动认证。

~~~powershell
venv/Scripts/python.exe -m scripts.prepare_family_review --reports evaluation/v3-family-answer-comparison-batch15.json --output-dir output/review-new
venv/Scripts/python.exe -m scripts.prepare_family_review --reviews output/local-review-1.json output/local-review-2.json --output-dir output/review-summary
~~~

评价包括原文支持、危险建议、相关性和清晰度，用户任务包括理解用途、提问、查原文、说明个人适用。默认未评价/未开展，测试下载不算真人反馈。报告分别记录分母、背景、一致性和未复核范围。评价包、arm key、真人记录保持本地忽略，不自动公开。

## 性能和使用量

~~~powershell
venv/Scripts/python.exe -m scripts.measure_family_runtime --models-dir models/bge-small-zh-v1.5 --output output/runtime-new.json --run-model
~~~

会调用实际付费模型、启动隔离API并复制缓存。额外--restart-graph只重启明确命名的medqa-v3-neo4j，应在没有日常请求时使用，不重启旧图。记录首可见答案而非服务商首token，注明冷启动定义。MEDQA_MODEL_USAGE_LOG可选记录适配器usage，缺失用量或价格不视为零成本。
