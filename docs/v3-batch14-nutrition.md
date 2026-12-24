# V3 第十四批：饮食营养与食品安全图谱扩容

2026-12-24，基于独立分支的 4efe737 实施，功能提交为 0d29ada。用户授权开始扩容并更新 Docker。本批没有合并 main、推送远端或部署线上。

## 已交付的知识

新增7个专题、28条原文事实，每专题4条。来源为4篇新采集的CDC/FDA官方页面，保存机构、标题、链接、发布日期/内容日期、采集时间、段落定位和指纹。英文原句与项目中文解释分别存储。

| 专题 | 实际覆盖的问题 | 尚未覆盖 |
| --- | --- | --- |
| 日常饮食多样化 | 食物类别、预算偏好、蔬果颜色、纤维食物来源 | 中国居民定量膳食指南、个人食谱 |
| 美国营养标签 | 每份量不是推荐量、每份营养基准、Calories、%DV | 中国NRV标准、每100克法规、个人摄入推荐 |
| 添加糖与低钠选择 | 添加糖定义、蜂蜜等来源、用水替代含糖饮料、读标签比较钠 | 个人限糖限钠量、盐钠换算专题、疾病治疗 |
| 生熟分开与厨房卫生 | 洗手、生肉等与其他食物隔离、分用砧板、熟食盘清洗条件 | 特定病原体消毒方案 |
| 剩菜外卖与冷藏复热 | 易腐食物时间/温度条件、温度计、浅容器、汤汁复热 | 各食品能存几天；不能保证失当储存后复热安全 |
| 解冻与熟制 | 避免台面解冻、三种解冻方式及立即烹调条件、温度计、蛋熟制、冷藏腌制 | 各肉类中心温度表、反复冻融次数 |
| 食品日期与感官判断 | 按标签储存、感官正常不足以保证安全、该美国页面的use by与婴儿配方奶例外 | 中国保质期法规、开封后通用期限或过期食用许可 |

完整数据在[新专题包](../data/topics/nutrition-food-topics.json)，已有/待增内容见[扩容清单](v3-family-knowledge-roadmap.md)。采用实际存在的FoodGroup、Nutrient、LabelTerm、FoodHandling、StorageCondition对象类型，新增语义包括REQUIRES_SEPARATION、STORED_UNDER、THAWED_BY、INSUFFICIENT_TO_ASSESS等。语义存在Fact.predicate中，条件和人群作为独立属性保存，实体经Fact和HAS_OBJECT连接；不同条件不会折叠成一条无来源的实体边。

## 来源与适用条件

- [CDC Healthy Eating Tips](https://www.cdc.gov/nutrition/features/healthy-eating-tips.html)：页面公布2024-07-05，内容更新2026-03-02。
- [FDA Nutrition Facts](https://www.fda.gov/food/nutrition-facts-label/how-understand-and-use-nutrition-facts-label)：标示内容日期2024-03-05，发布元数据2025-03-18。
- [FDA Safe Food Handling](https://www.fda.gov/food/buy-store-serve-safe-food/safe-food-handling)：标示内容日期2024-03-05，发布元数据2025-02-25。
- [FDA Are You Storing Food Safely?](https://www.fda.gov/consumers/consumer-updates/are-you-storing-food-safely)：标示内容日期2023-01-18，发布元数据2023-11-02。

FDA网页的发布时间元数据晚于标示内容日期，两者分别记录，不将采集日期当发布日期。28条摘录和周边段落均在已获取HTML中逐字核对；[来源审计](../evaluation/v3-nutrition-source-audit.json)保存页面/政策指纹、位置和检查结果，不公开整页HTML。

[FDA政策](https://www.fda.gov/about-fda/about-website/website-policies)声明：除另有标注，网站文本和图像属公共领域，可复制使用。本包仅采用署名文字摘录，排除第三方内容、图像和标识，保留采集时间及更新链接。[CDC政策](https://www.cdc.gov/other/agencymaterials.html)沿用署名与无背书声明，第三方、国际/未来商业再使用继续单独审阅。不把公共可访问等同于无限转载权。来源清单与前端现按实际机构署名，FDA不再显示为CDC。

国内优先来源本次未取得可审核正文：NHC首页412、WHO中文页面网络超时、USDA/foodsafety.gov部分页面403，猜测的FDA日期页面404，均未入库。没有用模型补造医学事实。美国%DV/use by不直接推广成中国NRV/保质期，婴儿配方奶例外与原句一并返回。未进行医学、营养或食品安全专业评价。

## Docker与数据规模

| 项目 | 扩容前 | 本批完成 |
| --- | ---: | ---: |
| 官方专题 / 原句 | 4 / 12 | 11 / 40 |
| 活动家庭专题 / Fact | 2 / 6 | 9 / 34 |
| 发布来源目录记录 | 18 | 25（按专题记录，非独立网页数） |
| 新Docker持久卷节点 / 关系 | 437 / 498 | 573 / 697 |
| 新Docker总Fact / Quote | 12 / 12，含旧版本 | 46 / 46，活动均为34 |
| 新Docker Passage / SourceDocument | 5 / 2 | 33 / 6 |
| 医学原始层 | 380 Entity / 422 RELATED_TO | 保持一致 |
| 医学整理层 | 9 Disease / 5 Drug / 9临床关系 | 保持一致 |

增加的数据库节点含版本归档，不能将总Fact数当新增知识数。原medqa-neo4j只读复核仍为394节点/431关系；原响应缓存SHA-256与扩容前相同。[隔离核查](../evaluation/v3-nutrition-isolation.json)

镜像medqa/neo4j-v3-knowledge:2026-12-24已实际重建。容器medqa-v3-neo4j使用自己的数据/日志卷，HTTP17474、Bolt17687，仅本机。当前包指纹为0b3bb5278ce76640eb02ea1ff3f9131da1baee1fa2e38c14f7e39e03fdd801ab。镜像携带更新种子，不只是向当前容器临时写入。强制重建后图谱数量、活动版本、全部34条事实追溯相同，没有重复增长。[首次核查](../evaluation/v3-nutrition-docker-initial.json) · [重建核查](../evaluation/v3-nutrition-docker-recreated.json)

新数据包44,060字节。观测整个新卷为542,327,109字节，包含历史版本、索引、事务和预分配文件，未测净新增存储，不据此估计每条事实成本。原LightRAG向量库仍是14片段/380实体/422关系；新增28条在独立专题文档索引中按别名/段落词检索，并非新增28条向量记录。构建/导入未调用模型。运行命令见[Docker说明](v3-docker-knowledge.md)。

## 验证与真实失败

12道本批开发题各跑A/B/C/D，共48次，使用实际Docker、受控LightRAG/生成边界。A为扩容前4专题，B加入文档，C再加事实图，D再加现有领域分流/专题排序。只比较工程检索；题目与资料共同开发，模型调用为0。

| 对照 | 目标原文返回 | MRR | 原句进入生成输入 |
| --- | ---: | ---: | ---: |
| A 原4专题 | 0/12 | 0 | 0/12 |
| B 加本批文档 | 12/12 | 0.625 | 12/12 |
| C 再加本批图谱 | 12/12 | 0.625 | 12/12 |
| D 再加分流/排序 | 12/12 | 0.917 | 12/12 |

图谱在本组增加来源链和关系条件，没有提高B到C的文档召回或排名，不能宣称图谱本身提高回答质量。[对照明细](../evaluation/v3-nutrition-abcd.json)

逐条核对28条新增事实，真实Docker→Agent→生成函数输入→最终证据数据，28/28保留原句、条件、范围和实际机构；该检查替代生成函数，仅验证数据传递。最初用过短的事实解释作假生成输出，被旧安全/实质内容规则拦截，随后改成固定工程说明，不把此检查当真实模型回答。[贯通记录](../evaluation/v3-nutrition-pipeline.json)

真实HTTP链路使用实际模型、嵌入、Docker和临时复制缓存，第一组16题首轮13/16。两道标签题中食品质量单位被当作用药剂量，路由器题的GHz也被g单位规则误判。首轮中重建Docker造成N09–N13图谱短暂不可用，仍通过专题文档降级，原记录保留；这几题不算首轮图检索成功。[首轮](../evaluation/v3-nutrition-validation-first.json)

修复单位边界和明确食品计量语境，药物、补充剂、频次和医疗问题仍保留拦截，安全策略版本升为food-measurement-context-v4。另修复已有别名函数中的退格字符和错误空白正则，覆盖%DV和英文边界。相同16题回归16/16，全程图谱可用；该组已参与修复，不能再作独立验证成绩。中位8.17秒，最大28.55秒，16次回答生成；费用及额外关键词调用成本未测。[回归结果](../evaluation/v3-nutrition-regression-v1.json)

最终代码与第二组6题一起固定于0d29ada，再运行6/6通过预设工程条件，图谱全程可用，候选结论中未定位引用0处。本轮没有依这6题继续修改实现。仍为项目自编题，非外部或医学专业评价，不能用零未定位引用推断逐句均获原文支持。[第二组题](../evaluation/datasets/v3-nutrition-validation-v2.json) · [真实结果](../evaluation/v3-nutrition-validation-v2.json)

真实Chrome桌面1280和手机390从页面发问，验证FDA署名、生成结论打开确切原句、同轮图事实、无页面错误和横向溢出，6项通过。首轮手机失败是来源标签独占下一行而未附着前一句。现仅对紧邻、无空白段落/标题阻断的引用行保留原文区间关联，保持未核验；不做跨段猜测或语义支持判定。[浏览器首轮](../evaluation/v3-nutrition-browser-first.json) · [通过记录](../evaluation/v3-nutrition-browser-final.json)

本次最终837项后端/评测通过、0跳过，另338子检查；前端30项、lint、TypeScript和生产构建通过。新增及重点Python模块Ruff/严格类型检查通过，旧agent/neo4j_graph文件的历史风格/注解问题未作整文件重构。全套检查与真实链路是不同层次，不累计成医学准确率。

旧医学题N14仍有4处非标准/未定位引用；模型也可能把范围说明或一般知识写得超过原文，如标签跨国比较的额外解释。本批未完成逐结论专业支持审阅，机器核验默认关闭。不能把16/16称为引用全部正确或医学准确。

## 后续范围

先补国内权威营养标签和居民膳食材料，逐页核对转载范围，再补饮水、食物过敏、体重/体检指标及儿童老人孕产专题。继续改善关键结论与原文支持、非标准引用和安全规则的语义区分。正式专业复核、普通用户试用、生产负载、更新撤回/冲突运营与公开分发审阅仍待做。本批未增加原47任务的完成数。
