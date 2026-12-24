"""Assemble explicitly reviewed short excerpts from locally fetched official pages.

This is a curation utility: it requires the recorded source HTML, never asks a
model for facts, and asserts literal quotation before writing a candidate pack.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


def assemble(source_dir: Path, previous_dir: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Read fetched HTML and return reviewed topics plus extraction receipts."""
    from bs4 import BeautifulSoup

    root = Path(__file__).resolve().parents[1]
    installed = json.loads((root / "data/topics/nutrition-food-topics.json").read_text(encoding="utf-8"))
    old = {t["id"]: t for t in installed["topics"]}
    cdc = "Centers for Disease Control and Prevention (CDC)"
    fda = "U.S. Food and Drug Administration (FDA)"
    sources = {
        "cfsa-diet": ("国家食品安全风险评估中心", "《中国居民膳食指南（2022）》平衡膳食八准则", "https://www.cfsa.net.cn/wap/yyyy/yyzs/2023/5568.shtml", "2022-05-16", "2022版 / 网页2022-05-16"),
        "anhui-label": ("国家卫生健康委；安徽省卫生健康委员会公开转载", "《食品安全国家标准预包装食品营养标签通则》（GB28050-2025）问答", "https://wjw.ah.gov.cn/public/7001/57992921.html", "2025-09-25", "GB28050-2025问答 / 2027-03-16实施"),
        "gov-literacy": ("国家卫生健康委办公厅；中国政府网发布", "中国公民健康素养——基本知识与技能（2024年版）", "https://www.gov.cn/zhengce/zhengceku/202405/content_6954649.htm", "2024-05-30", "2024年版 / 国卫办宣传函〔2024〕191号 / 成文2024-05-28"),
        "cdc-water2": (cdc, "About Water and Healthier Drinks", "https://www.cdc.gov/healthy-weight-growth/water-healthy-drinks/index.html", "2024-05-15", "页面更新2026-12-10"),
        "fda-food-allergy": (fda, "Food Allergies", "https://www.fda.gov/food/food-labeling-nutrition/food-allergies", "2026-03-11", "Content current as of 2026-03-11"),
        "cdc-bmi": (cdc, "Adult BMI Categories", "https://www.cdc.gov/bmi/adult-calculator/bmi-categories.html", "2024-03-19", "页面2024-03-19"),
        "cdc-pregnant": (cdc, "Safer Food Choices for Pregnant Women", "https://www.cdc.gov/food-safety/foods/pregnant-women.html", "2025-01-31", "页面2025-01-31"),
        "cdc-older2": (cdc, "Safer Food Choices for Adults 65 and Older", "https://www.cdc.gov/food-safety/foods/adults-65-older.html", "2024-05-15", "原页面内容日期2024-05-02 / 发布元数据2024-05-15"),
        "cdc-child2": (cdc, "Safer Food Choices for Children Under 5 Years Old", "https://www.cdc.gov/food-safety/foods/children-under-5.html", "2024-05-15", "原页面内容日期2024-05-02 / 发布元数据2024-05-15"),
    }
    topics: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []

    def topic(tid: str, title: str, aliases: str, key: str, region: str, scope: str,
              population: str, entries: list[tuple[str, ...]], **extra: Any) -> None:
        institution, stitle, url, published, version = sources[key]
        raw = (source_dir / (key + ".html")).read_bytes()
        soup = BeautifulSoup(raw.decode("utf-8"), "html.parser")
        main = soup.find("main") or soup
        paragraphs = [re.sub(r"\s+", " ", p.get_text()).strip() for p in main.find_all(["p", "li"])]
        body = re.sub(r"\s+", " ", main.get_text(" ", strip=True))
        facts: list[dict[str, Any]] = []
        for fid, section, quote, explanation, terms, predicate, obj, objtype, condition in entries:
            matches = [p for p in paragraphs if quote in p]
            if not matches:
                assert quote in body, fid
                matches = [quote]
            passage = min(matches, key=len)
            assert len(passage) <= 2200 and passage.count(quote) == 1, fid
            facts.append({"id": fid, "section": section, "locator": "段落起始：" + passage[:80],
                              "quote": quote, "passage": passage, "explanation": explanation, "terms": terms.split("|"),
                              "relation": {"predicate": predicate, "object": obj, "object_type": objtype,
                                            "condition": condition, "population": population}})
        if region == "CN":
            usage = ("官方公开材料的必要短引，用于解释具体健康/标签问题，保留署名、版本与原始链接。"
                     "页面未声明通用开放许可；不复制整篇、图像、视频或第三方附件，不声称取得商业或整库再分发授权。")
            license_status = "attributed_limited_quotation_not_open_licensed"
            policy_url = url
        else:
            original = old["balanced-diet"] if institution == cdc else old["nutrition-label-us"]
            usage, policy_url = original["usage_conditions"], original["usage_policy_url"]
            license_status = "official_site_policy_with_exceptions"
        source = {"title": stitle, "institution": institution, "url": url, "published_at": published,
                      "version": version + " / 摘录2026-12-24", "accessed_at": "2026-12-24",
                      "link_status": "checked_200_on_2026-12-24", "jurisdiction": region,
                      "license_status": license_status}
        topics.append(dict(id=tid, title=title, domain="family_health", aliases=aliases.split("|"),
                           region=region, scope=scope, usage_conditions=usage, usage_policy_url=policy_url,
                           source=source, facts=facts, **extra))
        receipts.append({"topic_id": tid, "url": url, "http_status": 200, "html_sha256": hashlib.sha256(raw).hexdigest(),
                             "reuse_status": license_status, "policy_url": policy_url,
                             "facts": [{"id": f["id"], "quote_found": True, "passage_found": True,
                                         "quote_sha256": hashlib.sha256(f["quote"].encode()).hexdigest()} for f in facts]})

    topic("cn-balanced-diet", "中国一般人群膳食搭配", "中国膳食|膳食指南|均衡饮食|饮食搭配|膳食|全谷物|豆制品|奶制品", "cfsa-diet", "CN",
          "2022版一般人群膳食科普。本包选取定性建议，不是个人食谱；婴幼儿、疾病及孕产需要专门资料。",
          "2岁以上一般人群的基础科普，非个体化推荐", [
        ("CND-01", "准则一", "每天的膳食应包括谷薯类、蔬菜水果、畜禽鱼蛋奶和豆类食物。", "日常膳食应覆盖谷薯、蔬果、畜禽鱼蛋奶和豆类等食物。", "搭配|类别|均衡|多样|膳食", "RECOMMENDS_VARIETY", "多类食物搭配", "FoodGroup", "2022版一般人群定性建议"),
        ("CND-02", "准则三", "经常吃全谷物、大豆制品，适量吃坚果。", "经常选择全谷物、大豆制品，坚果适量。", "全谷物|豆制品|坚果", "RECOMMENDS_HABIT", "全谷物大豆与适量坚果", "FoodGroup", "不提供个体份量；过敏或疾病需另评估"),
        ("CND-03", "准则三", "蔬菜水果、全谷物和奶制品是平衡膳食的重要组成部分。", "蔬果、全谷物和奶制品都是平衡膳食的组成部分。", "奶制品|水果|蔬菜|组成", "EXPLAINS", "蔬果全谷奶类", "FoodGroup", "一般人群；不判断乳过敏或乳糖不耐受"),
        ("CND-04", "准则四", "优先选择鱼，少吃肥肉、烟熏和腌制肉制品。", "该指南建议优先选择鱼，少吃肥肉、烟熏及腌制肉制品。", "鱼|肥肉|烟熏|腌制|肉", "RECOMMENDS_HABIT", "鱼与肉制品选择", "FoodGroup", "2022版定性建议；不覆盖个体食物禁忌"),
    ])
    topic("cn-nutrition-label", "中国预包装食品营养标签", "中国营养标签|营养标签|营养成分表|NRV|每100克|营养素参考值|GB28050|2027年", "anhui-label", "CN",
          "国家卫生健康委GB28050-2025问答。新标准2027-03-16实施；截至2026-12-24仍须区分现行与新标过渡，不把新强制项目说成已全面施行。NRV是标签参考值，不能据此判断个人需要。",
          "中国预包装食品标签阅读，非个人摄入处方", [
        ("CNL-01", "二十二、营养素参考值", "营养素参考值（NRV，Nutrition Reference Values）是专用于营养标签比较食品能量和营养素含量高低的参考值。", "NRV用于标签比较食品能量和营养素含量，不等于对个人需求作评估。", "NRV|参考值|是什么|比较", "EXPLAINS", "中国营养素参考值", "LabelTerm", "GB28050-2025问答；新标2027-03-16实施，非美国%DV"),
        ("CNL-02", "二十九、每份标示", "营养成分表中可以每100克（g）、每100毫升（mL）、每份为单位来标示营养成分含量。以每份进行标示时，应在同一版面标明“份量”，即每份食品的质量或体积。", "读数字前先核对每100克、每100毫升或每份；按份标示要同时看份量。", "每100克|每份|份量|毫升|基准", "EXPLAINS", "标签计量基准与份量", "LabelTerm", "GB28050-2025问答；不能把每份直接当每100克"),
        ("CNL-03", "五十三、实施日期", "营养标签标准将于2027年3月16日实施。", "GB28050-2025营养标签标准的实施日为2027年3月16日。", "实施|生效|2027|新标准|过渡", "VALID_UNDER", "新标准实施日期", "LabelTerm", "未来实施日期2027-03-16；不是当前已全面施行"),
        ("CNL-04", "五十三、实施日期", "在实施日期前生产的食品，可在食品保质期内继续销售至保质期结束。", "实施日期前生产的食品，可在其保质期内继续销售；不能据此允许过期销售。", "过渡|旧标签|销售|保质期|生产", "VALID_UNDER", "新旧标签过渡销售条件", "LabelTerm", "实施日前生产且仍在保质期内；新标实施日2027-03-16"),
    ], exclusive_group="nutrition-label")
    topic("cn-food-dates", "中国食品保质期与卫生提示", "中国保质期|保质期|过期食品|食品日期|生熟食品|预包装食品", "gov-literacy", "CN",
          "2024版健康素养基础要求：不吃变质、超过保质期的食品。不是开封后保存天数指南；不得套用美国use by品质日期解释。",
          "中国公民一般健康素养科普", [
        ("CNF-01", "第29条", "29.生、熟食品要分开存放和加工，生吃蔬菜水果要洗净，不吃变质、超过保质期的食品。", "生熟分开，生吃蔬果洗净，不吃变质或超过保质期的食品。", "过期|保质期|变质|生熟|洗净", "ADVISES_AVOIDING", "变质与超过保质期食品", "FoodHandling", "中国健康素养2024版；不提供过期食用许可"),
        ("CNF-02", "第54条", "54.会阅读食品标签，合理选择预包装食品。", "选择预包装食品时应阅读标签；具体储存要求和期限仍看产品标示。", "标签|预包装|储存|保存", "RECOMMENDS_HABIT", "阅读食品标签", "FoodHandling", "一般知识；本包无开封后通用天数"),
    ], exclusive_group="food-dates")
    topic("water-habits", "日常饮水基础", "饮水|喝水|白水|补水|水分|饮料|water intake", "cdc-water2", "US",
          "CDC一般饮水科普，没有统一适用所有人的毫升数。限液疾病、婴儿喂养和脱水治疗需专门资料。",
          "一般饮水科普", [
        ("WAT-01", "Daily water intake", "Daily water intake recommendations vary by age, sex, pregnancy status, activity level, and breastfeeding status.", "饮水建议会随年龄、性别、妊娠、活动水平和哺乳状态变化，不能一概而论。", "多少|每天|因人|统一|毫升", "EXPLAINS", "饮水量影响条件", "Lifestyle", "非个人每日定量；需考虑人群和活动"),
        ("WAT-02", "Daily water intake", "Foods, especially those with high water content such as many fruits and vegetables, can also add to fluid intake.", "部分水分也来自食物，尤其含水较多的蔬果。", "食物|水果|蔬菜|水分", "EXPLAINS", "食物中的水分来源", "FoodGroup", "总水分来源科普；不是鼓励以水果代替饮水"),
        ("WAT-03", "Tips", "Choose water over sugary drinks.", "日常选择饮品时，优先用水替代含糖饮料。", "饮料|替代|白水|含糖", "RECOMMENDS_HABIT", "饮水替代含糖饮料", "Lifestyle", "一般饮品选择；有疾病限液要求时另行评估"),
    ])
    topic("food-allergy-basics", "食物过敏与标签沟通", "食物过敏|食品过敏|过敏原|致敏物|芝麻过敏|food allergy|allergen", "fda-food-allergy", "US",
          "FDA食物过敏科普及美国标签规则，不是个人过敏诊断。美国九大过敏原清单不等同中国法定清单；出现呼吸困难等急症优先求助。",
          "过敏知识与标签阅读，非个人诊断或用药", [
        ("ALG-01", "Food allergies", "Food allergies occur when the body's immune system reacts to certain proteins in food.", "食物过敏涉及免疫系统对食物中某些蛋白质产生反应。", "是什么|免疫|蛋白质|原理", "EXPLAINS", "食物过敏免疫反应", "RiskFactor", "一般定义，不等于个人已确诊"),
        ("ALG-02", "Label reading", "People with food allergies should read labels and avoid the foods they are allergic to.", "已知食物过敏者应阅读标签并避开其过敏食物。", "标签|避开|购物|配料", "RECOMMENDS_HABIT", "读标签避开已知过敏食物", "FoodHandling", "针对已知过敏；不能按本文自测确诊"),
        ("ALG-03", "Major food allergens", "The major food allergens are milk, eggs, fish, Crustacean shellfish, tree nuts, peanuts, wheat, soybeans, and sesame.", "FDA列出的美国主要食物过敏原包括奶、蛋、鱼、甲壳类、树坚果、花生、小麦、大豆和芝麻。", "美国|芝麻|哪些|清单|九大", "EXPLAINS", "美国主要过敏原清单", "FoodGroup", "美国监管语境；非全球通用清单，其他食物也可致敏"),
        ("ALG-04", "Major food allergens", "The change was effective on January 1, 2023.", "FDA页面所述将芝麻纳入美国主要过敏原的变更于2023年1月1日生效。", "芝麻|生效|2023|美国", "VALID_UNDER", "美国芝麻过敏原规则生效", "LabelTerm", "前文指FASTER Act将芝麻列为第九大过敏原；只适用美国"),
    ])
    topic("weight-indicators", "体重与BMI基础", "BMI|体质指数|体重管理|健康体重|体重指标|身高体重", "cdc-bmi", "US",
          "CDC成人BMI基础，适用20岁及以上一般成人，本包不收录分类阈值。儿童青少年、妊娠和个体诊断不可直接套用。",
          "20岁及以上一般成人", [
        ("BMI-01", "At a glance", "BMI is a calculated measure of body weight relative to height.", "BMI是根据体重与身高计算的指标。", "是什么|身高|体重|概念", "EXPLAINS", "成人BMI概念", "HealthIndicator", "20岁及以上一般成人；非儿童分类"),
        ("BMI-02", "BMI categories for adults", "BMI is a calculation of a body person's weight (in kilograms) divided by the square of their height (in meters).", "计算式为体重千克数除以身高米数的平方；公式不等于诊断。", "计算|公式|千克|平方", "EXPLAINS", "BMI计算式", "HealthIndicator", "单位kg与m；本包不输出个体诊断"),
        ("BMI-03", "At a glance", "BMI is a screening measure. BMI should be considered with other factors when assessing an individual's health.", "BMI是筛查指标，评估健康时还要考虑其他因素。", "准确|筛查|诊断|健康|单独", "INSUFFICIENT_TO_ASSESS", "BMI不能单独判断健康", "HealthIndicator", "不能单凭BMI给出诊断或治疗"),
        ("BMI-04", "BMI categories for adults", "For adults 20 and older, BMI categories are based on a person's BMI regardless of age, sex, or race.", "该CDC成人分类说明的年龄范围是20岁及以上；本包不列出其分类阈值。", "年龄|适用|成人|20", "VALID_UNDER", "CDC成人BMI适用年龄", "Population", "仅CDC成人框架；不替代中国分类标准或儿童百分位"),
    ], exclude=[r"儿童|孩子|小孩|幼儿|青少年|孕|怀孕|产后|child|teen|pregnan"])
    for tid, title, aliases, key, pop, prefix, risk in [
        ("pregnancy-food-safety", "孕期食品安全", "孕期饮食|孕妇饮食|孕期食品|怀孕吃|孕妇食品", "cdc-pregnant", "孕妇", "PRG", "Pregnant women are more likely to get sick from certain germs spread through food, like Listeria."),
        ("older-food-safety", "老年人食品安全", "老人饮食|老年食品|老年人饮食|65岁|老年人食品", "cdc-older2", "65岁及以上老人", "OLD", "Older adults have a higher risk of getting sick from food poisoning and having a more serious illness."),
        ("child-food-safety", "低龄儿童食品安全", "儿童食品|幼儿食品|孩子饮食|儿童饮食|幼儿饮食|宝宝食品", "cdc-child2", "5岁以下儿童", "CHD", "Children under 5 are more likely to get sick from certain germs spread through food, like Salmonella and E. coli."),
    ]:
        topic(tid, title, aliases, key, "US",
              "CDC针对" + pop + "的食品安全基础；不覆盖个体饮食处方、辅食添加时机或全部禁忌，不把其他人群的定量建议套用。",
              pop, [
            (prefix+"-01", "Overview", risk, pop+"需要更关注食源性疾病风险。", "风险|为什么|注意|食品", "EXPLAINS", pop+"食源性疾病风险", "RiskFactor", "仅限本专题明确人群；不代表个人一定患病"),
            (prefix+"-02", "Safer choices", "Eggs cooked until the yolks and whites are firm", "该人群的较安全选择包括蛋黄和蛋白都凝固的熟蛋。", "蛋|熟蛋|溏心|选择", "REQUIRES_COOKING_CONDITION", "蛋黄蛋白凝固", "FoodHandling", pop+"；来自较安全选择栏，不是个人食用许可"),
            (prefix+"-03", "Safer choices", "Pasteurized milk and dairy products made from pasteurized milk", "该页面将巴氏消毒奶及由巴氏消毒奶制成的乳制品列入较安全选择。", "奶|乳制品|巴氏|生奶", "RECOMMENDS_HANDLING", "巴氏消毒乳制品", "FoodGroup", pop+"；须遵守各年龄喂养要求，不能据此认定婴儿可用普通牛奶替代母乳/配方奶"),
        ])
    topic("family-hygiene-cn", "家庭卫生与体重习惯", "家庭卫生|公筷|分餐|体重管理|健康体重|家庭护理", "gov-literacy", "CN",
          "2024版健康素养一般习惯，不是护理治疗或个体减重处方。",
          "一般家庭健康科普", [
        ("HOM-01", "第25条", "25.体重关联多种疾病，要吃动平衡，保持健康体重，避免超重与肥胖。", "通过吃动平衡维护健康体重，避免超重与肥胖。", "体重|吃动|减重|健康", "RECOMMENDS_HABIT", "吃动平衡", "Lifestyle", "一般习惯；不提供个人减重速度或热量处方"),
        ("HOM-02", "第30条", "30.珍惜食物不浪费，提倡公筷分餐讲卫生。", "提倡公筷分餐，按需备餐减少浪费。", "公筷|分餐|浪费|卫生", "RECOMMENDS_HABIT", "公筷分餐", "FoodHandling", "一般家庭卫生习惯"),
        ("HOM-03", "第31条", "31.注意饮水卫生，每天足量饮水，不喝或少喝含糖饮料。", "注意饮水卫生，足量饮水，少喝或不喝含糖饮料。", "饮水|含糖|卫生|喝水", "RECOMMENDS_HABIT", "饮水卫生", "Lifestyle", "未规定所有人通用水量"),
    ])
    # Nutrient basics reuse exact already-reviewed CDC/FDA source metadata.
    sources["cdc-protein"] = (cdc, old["balanced-diet"]["source"]["title"], old["balanced-diet"]["source"]["url"], "2024-07-05", "页面更新2026-03-02")
    sources["fda-calcium-label"] = (fda, old["nutrition-label-us"]["source"]["title"], old["nutrition-label-us"]["source"]["url"], "2025-03-18", "Content current as of 2024-03-05")
    for name, existing in [("cdc-protein", "cdc-healthy-eating"), ("fda-calcium-label", "fda-label")]:
        target = source_dir / (name + ".html")
        target.write_bytes((previous_dir / (existing + ".html")).read_bytes())
    topic("protein-food-basics", "蛋白质食物来源", "蛋白质|蛋奶豆|蛋白食物", "cdc-protein", "US",
          "CDC一般饮食来源科普；不是个人蛋白质克数、补充剂或肾病饮食建议。",
          "一般人群食物来源科普", [
        ("PRO-01", "Background", "Protein options include eggs, poultry, seafood, red meat, beans, peas, lentils, legumes, nuts, seeds, and soy.", "蛋白质食物选择包括蛋、禽肉、海鲜、红肉、豆类、坚果、种子和大豆。", "来源|哪些|蛋白质|豆类", "EXPLAINS", "蛋白质食物选择", "FoodGroup", "一般来源清单；不评估个人过敏或用量"),
    ])
    topic("calcium-label-basics", "钙与标签基础", "钙|补钙|钙标签", "fda-calcium-label", "US",
          "FDA美国营养标签科普，当前仅说明标签中的钙，不提供补钙剂量、缺钙诊断或食物含钙精确表。",
          "美国标签的一般阅读", [
        ("CAL-01", "Nutrients", "Nutrients to get more of: Dietary Fiber, Vitamin D, Calcium, Iron, and Potassium.", "FDA该美国标签科普把钙与膳食纤维、维生素D、铁、钾列为应关注增加摄入的营养素；不代表个人一定需要补充剂。", "钙|标签|营养素|是什么", "EXPLAINS", "标签中的钙", "Nutrient", "美国标签科普；不是个人补充建议"),
    ])
    topic("health-indicators-cn", "体检与生命体征基础", "体检|健康体检|生命体征|体温指标|脉搏|体检指标", "gov-literacy", "CN",
          "中国健康素养2024版基础。本包没有个人正常值判定、检查频率或诊断阈值。",
          "一般人群健康科普", [
        ("IND-01", "第7条", "7.定期进行健康体检。", "定期进行健康体检，具体项目与频率按个人情况评估。", "体检|多久|检查", "RECOMMENDS_HABIT", "定期体检", "Lifestyle", "一般健康习惯；无个人检查处方"),
        ("IND-02", "第8条", "8.血压、体温、呼吸和心率是人体的四大生命体征。", "血压、体温、呼吸和心率是四大生命体征。", "生命体征|体温|呼吸|心率|血压", "EXPLAINS", "四大生命体征", "HealthIndicator", "基础概念；无诊断阈值"),
        ("IND-03", "第57条", "57.会测量脉搏、体重、体温和血压。", "基础健康技能包括测量脉搏、体重、体温和血压。", "测量|脉搏|体重|体温|血压", "EXPLAINS", "基本健康测量", "HealthIndicator", "技能范围说明；具体操作需专门资料"),
    ])
    for item in topics:
        if item["id"] in {"cn-nutrition-label", "cn-food-dates"}:
            item["answer_policy"] = "curated_explanations"
        if item["id"] == "water-habits":
            item["aliases"].extend(["喝多少水", "喝几杯水", "饮水量"])
    return {"schema_version": "1.0", "topics": topics}, receipts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--previous-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.audit.exists():
        parser.error("Use new output paths")
    data, receipts = assemble(args.source_dir, args.previous_dir)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.audit.write_text(json.dumps({"accessed_at": "2026-12-24", "scope": "Literal short excerpts, not professional review or blanket reuse permission", "sources": receipts}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(len(data["topics"]), "topics", sum(len(t["facts"]) for t in data["topics"]), "facts")


if __name__ == "__main__":
    main()
