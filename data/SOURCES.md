# 数据来源与许可证记录

最新第十六批：8专题21事实来自3页CFSA和2页中国营养学会（CNS）文字，当前官方32专题/99摘录，目录46记录含14旧整理文件。CNS全谷文章作者田粟（河北医科大学公共卫生学院），钙来源文作者魏九玲/马姗婕（《食物营养速查》编写组）；只选定义/来源/范围清楚的必要短引文，不收录个人补充量、疾病疗效或书籍成分表。各页面有版权，无通用开放许可，署名/链接及有限引用不表示已获商业或整库镜像分发授权。正文/指纹/原句核对见[本批审计](../evaluation/v3-practical-source-audit-batch16.json)，选择和排除理由见[第十六批](../docs/v3-batch16-practical.md)。运行不依赖外部下载目录。

当前 v3 来源盘点见 [逐文档清单](source-catalog.json) 与 [v3 审核记录](../docs/v3-user-experience-review.md)。下文为历史说明，文件中的来源和许可证声明尚未完成权威性、书目与授权复核；不得据此认定全部资料已获专业审核或允许商业使用。

第十五批新增13专题/38事实，官方合计24专题/78摘录。中文采用CFSA平衡膳食八准则、安徽卫健委转载国家卫健委的营养标签新标准问答、中国政府网国家卫健委2024健康素养通知；逐页核对短原句、位置、机构、发布日期及指纹。GB28050-2025实施日为2027-03-16，保留未来实施与过渡条件。中文页面未发现通用开放许可，记录为attributed_limited_quotation_not_open_licensed，限必要署名短引文，不含全文/图片/视频，不声明已获商业、镜像或不受限再分发权。中国政府网政策 https://www.gov.cn/home/2014-02/23/content_5046258.htm 及各发布方版权仍适用；商业发布和完整知识镜像分发需进一步审核。CDC/FDA沿用逐来源政策及第三方例外。项目解释非官方译文、来源存在非医学支持核验。见[本批来源审计](../evaluation/v3-family-source-audit-batch15.json)、[巡检](../evaluation/v3-family-source-update-final-batch15.json)和[实际范围](../docs/v3-batch15-family.md)。来源目录38条记录包含14份旧整理文档，并非38篇新来源。

> 更新日期: 2026-07-25
> Phase 3: 医疗知识库工程化建设

---

## 数据目录结构

```
data/
├── raw/
│   ├── diseases/       # 疾病知识 (9 个 .md 文件)
│   ├── drugs/          # 药物知识 (5 个 .md 文件)
│   ├── symptoms/       # 症状知识 (预留)
│   └── guidelines/     # 临床指南 (预留)
├── processed/          # 处理后的数据 (预留, 待 Neo4j 导入)
├── metadata/
│   └── index.json      # 元数据索引 (自动生成)
└── SOURCES.md          # 本文件
```

---

## 已导入数据清单

### 疾病知识 (data/raw/diseases/)

| 文件 | 实体 | ICD-10 | 类别 | 字符数 |
|------|------|:--:|------|:--:|
| diabetes-type2.md | 2型糖尿病 | E11 | 内分泌与代谢 | ~550 |
| hypertension.md | 高血压 | I10 | 心血管 | ~520 |
| common-cold.md | 感冒 | J00-J06 | 呼吸系统 | ~480 |
| hyperlipidemia.md | 高脂血症 | E78 | 内分泌与代谢 | ~550 |
| coronary-heart-disease.md | 冠心病 | I20-I25 | 心血管 | ~650 |
| copd.md | 慢性阻塞性肺疾病 | J44 | 呼吸系统 | ~630 |
| chronic-gastritis.md | 慢性胃炎 | K29 | 消化系统 | ~620 |
| stroke.md | 脑卒中 | I60-I69 | 神经系统 | ~750 |
| bronchial-asthma.md | 支气管哮喘 | J45 | 呼吸系统 | ~580 |

**小计**: 9 个疾病, ~5,330 字符

### 药物知识 (data/raw/drugs/)

| 文件 | 实体 | ATC | 类型 | 字符数 |
|------|------|:--:|------|:--:|
| metformin.md | 二甲双胍 | A10BA02 | 双胍类口服降糖药 | ~420 |
| aspirin.md | 阿司匹林 | N02BA01 | 非甾体抗炎药 | ~470 |
| amoxicillin.md | 阿莫西林 | J01CA04 | 青霉素类抗生素 | ~430 |
| omeprazole.md | 奥美拉唑 | A02BC01 | 质子泵抑制剂 | ~500 |
| nifedipine.md | 硝苯地平 | C08CA05 | 钙通道阻滞剂 | ~500 |

**小计**: 5 个药物, ~2,320 字符

### 总计

| 指标 | 数值 |
|------|------|
| 总文件数 | 14 |
| 总字符数 | ~7,650 |
| 元数据字段 | source / entity_type / name / aliases / standard_code / category / license / dates |
| 格式 | Markdown + YAML frontmatter |

---

## 数据来源详情

### 当前数据: 公有领域医学教科书知识

- **来源**: 基于公开医学教科书知识人工整理
- **许可证**: 公有领域（医学知识点本身不受版权保护，文字表述为自主编写）
- **覆盖**: 内分泌/心血管/呼吸/消化/神经系统常见疾病及常用药物
- **格式**: Markdown + YAML frontmatter（每个文件包含结构化元数据 + 自由文本正文）

### 元数据字段标准

每个 .md 文件包含 YAML frontmatter:

```yaml
---
source: "Public medical textbook knowledge — human-curated"
entity_type: "disease"          # disease | drug | symptom | guideline
name: "2型糖尿病"
icd10_code: "E11"              # ICD-10 (疾病) 或 ATC (药物)
category: "内分泌与代谢疾病"
created_date: "2026-07-25"
updated_date: "2026-07-25"
license: "Public Domain — factual medical knowledge, independently written"
aliases: ["Type 2 Diabetes Mellitus", "T2DM"]
---
```

---

## V3本批来源（2026-12-24）

已新增饮食/食品安全7专题、28条署名短摘录，使用CDC Healthy Eating Tips及FDA营养标签、安全处理、安全储存4篇官方页面。逐页原句、政策URL、日期和内容指纹见[本批来源审计](../evaluation/v3-nutrition-source-audit.json)，适用地区和未覆盖内容见[本批报告](../docs/v3-batch14-nutrition.md)。FDA公共领域政策保留另有标注例外，第三方内容/标识/图片排除；CDC沿用无背书和国际/商业再使用审阅限制。中文解释为项目整理，不是官方译文。未把中国NRV或保质期法规填充为已核实事实。

以下推荐来源与许可判断是2026-07历史记录，不能视为当前已完成逐数据集核验或公开分发授权。V3未摄入CMeIE/CBLUE/CMeKG研究包，当前判断见[扩容来源审核](../docs/v3-knowledge-expansion.md)。

## 推荐数据源（待后续获取，历史记录）

> ⚠️ License 审查日期: 2026-07-26 (Phase 4)
> 审查结论: 仅 CBLUE 3.0 (CC BY-NC-SA 4.0) 可安全用于学术研究

### 高优先级

| 数据源 | 描述 | 获取方式 | 许可证 | 审查状态 |
|--------|------|----------|--------|:--:|
| **CMeKG 2.0** | 中文医学知识图谱，含疾病/症状/药物/诊疗等 1万+ 实体 | http://cmekg.pcl.ac.cn/ | **CC-BY-ND** | ⚠️ 仅本地参考 |
| **CBLUE 3.0** | 中文医疗信息处理评测基准，含 18 个 NLP 数据集 | https://tianchi.aliyun.com/dataset/177390 | **CC BY-NC-SA 4.0** | ✅ 可用于学术 |
| **CMeEE-V2** | 中文医学命名实体识别数据集（9大类实体） | CBLUE 子集，天池下载 | CC BY-NC-SA 4.0 | ✅ 可用于学术 |
| **CMeIE-V2** | 中文医学文本实体关系抽取（53种关系） | CBLUE 子集，天池下载 | CC BY-NC-SA 4.0 | ✅ 可用于学术 |

### CMeKG 2.0 (CC-BY-ND) 限制说明

- ⚠️ **禁止演绎 (No Derivatives)**: 不可分发修改后的版本
- ✅ 可用于**本地研究参考**
- ✅ 可用于**论文对比实验引用**
- ❌ **不可**将转换/修改后的 CMeKG 数据纳入项目代码仓库
- 建议: 通过对比检验本项目知识图谱的覆盖度

### CBLUE 3.0 (CC BY-NC-SA 4.0) 使用条件

- ✅ 必须**署名** (BY): 引用 CBLUE 论文和天池页面
- ✅ 仅限**非商业**使用 (NC): 学术研究符合要求
- ✅ **相同方式共享** (SA): 衍生作品需沿用相同协议
- ✅ 可下载、修改、分发（同协议下）
- 📎 论文引用: Zhang N, Chen M, Bi Z, et al. CBLUE: A Chinese Biomedical Language Understanding Evaluation Benchmark. ACL 2022.

### 中优先级

| 数据源 | 描述 | 获取方式 | 许可证 |
|--------|------|----------|--------|
| **CHIP-CDN** | 临床术语标准化（ICD-10映射） | CBLUE 子集，天池下载 | CC BY-NC-SA 4.0 |
| **CHIP-STS** | 疾病问答语义相似度 | CBLUE 子集，天池下载 | CC BY-NC-SA 4.0 |
| **IMCS-V2** | 智能诊疗对话系统数据集 | CBLUE 子集，天池下载 | CC BY-NC-SA 4.0 |

### 后续参考

| 数据源 | 描述 | 链接 |
|--------|------|------|
| QASystemOnMedicalKG | 中文医疗 KG 问答系统（含数据） | https://github.com/longyaoyoudu/Multilevel_Decomposition_Medical_Agent |
| CMeKG Tools | CMeKG 工具链（NER/RE模型） | https://github.com/king-yyf/CMeKG |
| OpenKG 医疗数据集 | 开放知识图谱 — 医疗类 | http://data.openkg.cn/ |

---

## 数据使用原则

1. **优先使用公有领域知识**：医学教科书级别的知识属于公有领域
2. **标注来源**：所有外部数据集使用时必须在 YAML frontmatter 中标注 `source` 和 `license`
3. **合规使用**：仅使用允许学术研究用途的数据集（CC BY-NC-SA 等）
4. **不爬取受版权保护的内容**：不爬取百度百科、维基百科等
5. **敏感数据脱敏**：不使用包含真实患者信息的临床数据
6. **免责声明**：系统明确标注"不能替代医生诊断"
7. **每条知识可追溯**：通过 metadata 系统记录完整的来源链

---

## 变更记录

| 日期 | 变更 |
|------|------|
| 2026-07-25 | 初始创建，记录 MVP 数据和推荐数据源 |
| 2026-07-25 | Phase 3: 重建目录结构，14 个 .md 文件 + YAML frontmatter 元数据 |
| 2026-07-26 | Phase 4: License 审查完成 — CMeKG (CC-BY-ND, 仅本地) / CBLUE (CC BY-NC-SA 4.0, 可用) |
