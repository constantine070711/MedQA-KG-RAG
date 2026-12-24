"""Build selected Chinese-source short excerpts from inspected official HTML.

No model extraction, full-page redistribution or runtime source-directory dependency.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


def assemble(directory: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    from bs4 import BeautifulSoup

    sources = {
        "cfsa-diet": ("《中国居民膳食指南（2022）》平衡膳食八准则", "https://www.cfsa.net.cn/wap/yyyy/yyzs/2023/5568.shtml", "2022-05-16"),
        "cfsa-salt": ("【会看标签】合理控制你的‘盐值’", "https://www.cfsa.net.cn/yyyy/yyzs/2023/5575.shtml", "2022-05-16"),
        "cfsa-summer": ("夏季食品安全风险提示", "https://www.cfsa.net.cn/fxjl/zsyd/2026/17004.shtml", "2026-06-30"),
        "cns-wholegrain": ("慧吃全谷物，点亮营养餐桌", "https://www.cnsoc.org/knowledge/9926202012.html", "2026-05-08"),
        "cns-nutrition-data": ("不想吃错？控糖、补钙、烹饪、选零食，这4组数据帮你做对选择", "https://www.cnsoc.org/knowledge/9926202028.html", "2026-05-26"),
    }
    topics: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []

    def add(tid: str, title: str, aliases: str, key: str, scope: str,
            population: str, entries: list[tuple[str, ...]]) -> None:
        stitle, url, published = sources[key]
        raw = (directory / (key + ".html")).read_bytes()
        soup = BeautifulSoup(raw.decode("utf-8"), "html.parser")
        paragraphs = [re.sub(r"\s+", " ", p.get_text(" ", strip=True)) for p in soup.find_all(["p", "li"])]
        body = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
        facts = []
        for fid, section, quote, explanation, terms, predicate, obj, objtype, condition in entries:
            matches = [p for p in paragraphs if quote in p and len(p) <= 1800]
            if quote not in body:
                raise ValueError("Quote missing from inspected source: " + fid)
            passage = min(matches, key=len) if matches else quote
            if passage.count(quote) != 1:
                raise ValueError("Ambiguous passage: " + fid)
            facts.append({"id": fid, "section": section, "quote": quote, "passage": passage,
                          "locator": "段落起始：" + passage[:80], "explanation": explanation,
                          "terms": terms.split("|"), "relation": {"predicate": predicate,
                          "object": obj, "object_type": objtype, "population": population, "condition": condition}})
        topics.append({"id": tid, "title": title, "domain": "family_health", "region": "CN",
                       "aliases": aliases.split("|"), "scope": scope,
                       "answer_policy": "curated_explanations",
                       "usage_conditions": "官方公开材料的必要署名短引文；页面未声明通用开放许可。不复制全文、图片或视频，不声称取得商业或整库分发授权。",
                       "usage_policy_url": url,
                       "source": {"title": stitle, "institution": "中国营养学会（CNS）" if key.startswith("cns-") else "国家食品安全风险评估中心（CFSA）",
                                  "url": url, "published_at": published,
                                  "version": "发布" + published + " / 摘录2026-12-24",
                                  "accessed_at": "2026-12-24", "jurisdiction": "CN",
                                  "link_status": "checked_200_on_2026-12-24",
                                  "license_status": "attributed_limited_quotation_not_open_licensed"}, "facts": facts})
        audit.append({"topic_id": tid, "url": url, "html_sha256": hashlib.sha256(raw).hexdigest(),
                      "source_published_at": published, "facts": [{"id": f["id"], "quote_found": True,
                      "passage_found": True} for f in facts], "professional_review": "not_performed"})
        if tid == "cn-water-conditions":
            topics[-1]["exclude"] = ["儿童|婴|幼儿|孩子|孕|哺乳|限液|肾病|心衰"]
        if tid == "cn-salt-sodium":
            topics[-1]["exclude"] = ["盐酸|药片|服用|用药"]
        if tid == "cn-kitchen-handling":
            topics[-1]["aliases"].extend(["厨房洗手", "做饭前洗手", "处理生肉后", "厨房卫生"])

    add("cn-water-conditions", "中国一般成人条件化饮水", "饮水|喝水|喝多少水|饮水量|白水|补水|1500|1700|几杯水", "cfsa-diet",
        "2022膳食指南一般科普：定量仅限温和气候、低身体活动水平成年男女，不是所有人或个人处方；儿童、孕哺、限液疾病不能套用。",
        "温和气候、低身体活动水平的一般成年男性/女性", [
        ("CWA-01", "准则六", "足量饮水，少量多次。在温和气候条件下，低身体活动水平成年男性每天喝水1 700ml，成年女性每天喝水1 500ml。", "在温和气候、低身体活动水平条件下，该指南给一般成年男性1700毫升、成年女性1500毫升的每日喝水参考，强调少量多次；不是人人相同的个人目标。", "多少|每天|条件|1700|1500|毫升|几杯", "VALID_UNDER", "温和低活动成年男女饮水参考", "Lifestyle", "温和气候且低身体活动水平；男1700ml、女1500ml，非个体处方"),
        ("CWA-02", "准则六", "推荐喝白水或茶水，少喝或不喝含糖饮料，不用饮料代替白水。", "指南建议白水或茶水，少喝或不喝含糖饮料，不用饮料替代白水。", "饮料|茶|白水|含糖|替代", "RECOMMENDS_HABIT", "白水与含糖饮料选择", "Lifestyle", "一般成人科普；不覆盖疾病限液或婴儿喂养"),
    ])
    add("cn-salt-sodium", "中国食盐与钠标签基础", "盐|钠|食盐|盐钠换算|低钠|隐形盐|咸味|酱油|减盐", "cfsa-salt",
        "CFSA2022科普，钠与盐为质量折算，同单位1克钠约相当于2.5克盐，不是说所有含钠物质都是食盐。不提供个人限盐处方；不导入旧低钠标签阈值。",
        "一般食品标签阅读，非患者个体膳食方案", [
        ("CNA-01", "隐形盐示例", "按照1克钠相当于2.5克盐进行折算", "质量折算时，1克钠约相当于2.5克食盐；先统一质量单位，钠毫克数不能直接当食盐克数。", "换算|相当|1克|2.5|毫克|等于|多少", "EXPLAINS", "钠到食盐质量折算", "Nutrient", "质量单位必须一致；食盐当量不是实际添加盐测量"),
        ("CNA-02", "钠的来源", "钠广泛存在于日常的各类食物中，除盐以外，主要来源还包括调味品、食品添加剂中的钠，比如酱油、谷氨酸钠、碳酸氢钠等。", "钠不只来自食盐，还可能来自酱油及含钠调味品、食品添加剂。", "酱油|调味品|来源|添加剂|少放盐", "EXPLAINS", "食盐以外的钠来源", "FoodGroup", "来源举例，不判断单个产品实际钠含量"),
        ("CNA-03", "隐形盐", "有些含盐高的食物会被酸味、甜味、辣味等掩盖，使我们不易察觉，这就是被“藏起来”的“隐形盐”。", "酸甜辣等味道可能掩盖咸味，不能单凭尝起来不咸判断钠含量低；应看标签。", "不咸|咸味|隐形盐|酸|甜|标签", "INSUFFICIENT_TO_ASSESS", "味觉不能判断低钠", "FoodHandling", "定性提醒；比较标签须核对相同计量基准"),
    ])
    add("cn-wholegrains", "全谷物与日常主食选择", "全谷物|全谷|杂豆|粗粮|主食|谷类", "cfsa-diet",
        "2022一般人群膳食科普，当前只提供食物选择和搭配，不给个人谷物克数或以粗粮治疗疾病。",
        "2岁以上一般人群的基础科普，特殊人群另评估", [
        ("CWG-01", "准则一", "坚持谷类为主的平衡膳食模式。", "一般膳食以谷类为主并保持平衡，不等于只吃主食。", "主食|谷类|模式|搭配", "RECOMMENDS_HABIT", "谷类为主的平衡模式", "FoodGroup", "一般饮食模式，非个人食谱"),
        ("CWG-02", "准则三", "经常吃全谷物、大豆制品，适量吃坚果。", "日常可经常选择全谷物和大豆制品，坚果适量；不是越多越好。", "全谷|全谷物|大豆|坚果|选择", "RECOMMENDS_HABIT", "全谷大豆与适量坚果选择", "FoodGroup", "定性搭配；无个人份量或疾病疗效"),
    ])
    add("cn-protein-foods", "中国鱼禽蛋瘦肉食物选择", "蛋白质|蛋白食物|鱼禽蛋|瘦肉|深加工肉|蛋黄", "cfsa-diet",
        "2022一般膳食食物选择，没有个人蛋白质克数、肾病膳食方案或补充剂建议；不将肉类清单当作完整蛋白来源表。",
        "一般人群食物选择，疾病及过敏另评估", [
        ("CPF-01", "准则四", "鱼、禽、蛋类和瘦肉摄入要适量，平均每天120~200g。", "指南将鱼、禽、蛋和瘦肉作为适量选择的食物组；原文是食物组总量参考，不是每种分别的量，更不是个人蛋白质克数。", "来源|哪些|适量|总量|鱼|禽|瘦肉", "EXPLAINS", "鱼禽蛋瘦肉食物组", "FoodGroup", "一般膳食食物组参考，非个人蛋白质处方"),
        ("CPF-02", "准则四", "少吃深加工肉制品。", "该指南建议少吃深加工肉制品。", "深加工|加工肉|选择", "ADVISES_AVOIDING", "减少深加工肉制品", "FoodGroup", "少吃不等于绝对禁忌，不推断个体风险"),
    ])
    add("cn-food-storage", "家庭冷藏冷冻与开封储存", "冰箱|冷藏|冷冻|开封|储存|保存|贮存|剩菜|剩饭|室温|外卖", "cfsa-summer",
        "CFSA2026夏季食品安全提示；温度和时间建议不构成所有食品安全保证，开封后按具体标签，不给所有剩菜统一保存天数。",
        "一般家庭夏季采购与储存科普", [
        ("CST-01", "二、科学冷藏冷冻", "冰箱冷藏室温度应控制在0℃～4℃，冷冻室不高于-18℃。", "该夏季提示建议冷藏室0～4℃、冷冻室不高于-18℃；具体食品仍遵守标签，不表示放冰箱就能无限保存。", "温度|几度|冷藏|冷冻|冰箱", "STORED_UNDER", "冷藏冷冻温度条件", "StorageCondition", "一般家庭夏季提示；冷藏0～4℃，冷冻≤-18℃，非食品保鲜期限"),
        ("CST-02", "二、科学冷藏冷冻", "熟食和易腐烂食物在室温下存放不宜超过2小时。", "熟食及易腐食物在室温存放不宜超过2小时，应及时妥善储存；不能反推两小时内所有食物一定安全。", "室温|小时|放多久|外卖|熟食|易腐", "STORED_UNDER", "熟食易腐食物室温限制", "StorageCondition", "仅熟食和易腐食物、室温；非普遍安全承诺"),
        ("CST-03", "二、科学冷藏冷冻", "已开封的预包装食品，应按照标签标注的贮存条件存放，并尽快食用完毕。", "开封后的预包装食品按标签储存并尽快吃完；现有资料没有适用于全部开封食品的统一天数。", "开封|包装|标签|几天|多少天", "VALID_UNDER", "开封后按产品标签储存", "StorageCondition", "已开封预包装食品；未给统一天数"),
        ("CST-04", "二、科学冷藏冷冻", "剩菜剩饭应及时冷藏并尽快食用，再次食用前应确认未变质并彻底加热。", "剩菜剩饭及时冷藏、尽快食用，未变质时再次食用也要彻底加热；变质食品不能靠加热恢复安全。", "剩菜|剩饭|复热|热透|加热|再吃", "REHEATED_UNDER", "剩菜及时冷藏且彻底复热", "FoodHandling", "未变质并正确储存的剩菜；加热非安全补救保证"),
    ])
    add("cn-fiber-wholegrain", "全谷物定义与膳食纤维选择", "膳食纤维|纤维|全谷物|全麦|燕麦|糙米|粗粮", "cns-wholegrain",
        "中国营养学会2026科普，仅收录全谷物定义、纤维来源和标签选择，不引入疾病疗效、统一浸泡时长或定量治疗建议。",
        "一般人群食物选择，胃肠疾病及特殊人群另评估", [
        ("CFI-01", "1 什么是全谷物", "全谷物是指谷物或假谷物去除外壳等不可食用部分后的籽粒，它具有胚乳、胚、种皮等完整结构；即使经过碾磨、破碎、压片、发芽、发酵等方式加工，只要保留了完整籽粒组成仍属于全谷物。", "全谷物看是否保留完整籽粒组成，不是单看颗粒大小；磨粉或压片后仍可能是全谷物。", "定义|是什么|磨粉|压片|完整|区别", "EXPLAINS", "完整籽粒全谷物定义", "FoodGroup", "必须保留完整籽粒组成；不能仅据颜色或名称判定"),
        ("CFI-02", "2 全谷物营养价值", "与精制米面相比，全谷物保留下来的种皮和胚，其中含量丰富的膳食纤维", "与精制米面相比，全谷物保留的种皮和胚是膳食纤维的重要部分；这不等于所有粗粮制品都高纤维。", "膳食纤维|纤维|来源|精制|种皮|胚", "EXPLAINS", "全谷物种皮胚与膳食纤维", "Nutrient", "一般成分来源描述，无疾病预防或治疗承诺"),
        ("CFI-03", "3 如何购买全谷物", "选择膳食纤维含量高的，同时警惕脂肪和糖含量过高的产品", "购买全谷物产品也要看标签：关注膳食纤维，同时注意脂肪和糖，不凭全谷物宣传忽略其他成分。", "标签|选择|购买|脂肪|糖|高纤维", "RECOMMENDS_HABIT", "全谷物产品纤维糖脂一起看", "FoodHandling", "定性选择；无高纤维法定阈值或个人摄入量"),
    ])
    add("cn-calcium-foods", "钙的食物来源与份量边界", "钙|补钙|含钙|牛奶|虾皮|芝麻酱|豆腐干|奶类", "cns-nutrition-data",
        "中国营养学会2026科普仅选牛奶来源和虾皮/芝麻酱注意钠的短引文。不收录文中补充剂量、效率排名或食物含量表，不能按含钙高就建议大量食用。",
        "一般食物来源科普，非缺钙诊断/个人补充方案；乳过敏及婴幼儿喂养另评估", [
        ("CCA-01", "二 想补钙", "牛奶是钙的良好来源", "牛奶是钙的食物来源之一；不是每个人都必须喝，也不是婴儿喂养或乳过敏的个体适用结论。", "来源|哪些|牛奶|奶类|钙", "EXPLAINS", "牛奶作为钙食物来源", "FoodGroup", "一般来源，不给个人摄入量、补充剂量或婴儿替代喂养"),
        ("CCA-02", "二 想补钙", "虾皮和芝麻酱的钠含量也高，不宜大量食用。", "不能因为含钙就大量吃虾皮或芝麻酱，该文提醒还要留意钠；现有资料不提供具体个人食用克数。", "虾皮|芝麻酱|钠|大量|越多|补钙", "ADVISES_AVOIDING", "不因补钙大量食用高钠来源", "FoodHandling", "定性提醒，无食物效率排名或统一份量"),
    ])
    add("cn-kitchen-handling", "家庭加工与熟制条件", "解冻|冷冻食品|生熟|砧板|熟制|煮熟|中心温度|热透|肉类|整鸡|整鱼", "cfsa-summer",
        "CFSA2026夏季加工提示；70℃以上原句针对大块肉、整鸡、整鱼等彻底加热，不当作所有食品统一温度表，也未提供烹饪时长或解冻方法。",
        "一般家庭厨房加工科普", [
        ("CKH-01", "三、生熟分开", "处理过生鲜肉类、海鲜的厨具，不可再用于制作凉拌菜等直接入口食物，防止交叉污染。", "处理生肉海鲜的厨具不可直接拿来做凉拌菜等即食食物，避免交叉污染。", "生熟|砧板|厨具|凉拌|交叉污染", "REQUIRES_SEPARATION", "生鲜与直接入口食物厨具分开", "FoodHandling", "处理生鲜后的器具不能直接用于即食食物"),
        ("CKH-02", "三、烧熟煮透", "大块肉、整鸡、整鱼等食材制备时一定要彻底加热，确保中心温度达到70℃以上。", "该提示要求大块肉、整鸡、整鱼等彻底加热，中心温度达到70℃以上；不是所有食品通用温度或固定烹调分钟数。", "中心|温度|70|整鸡|整鱼|大块肉|煮熟", "REQUIRES_COOKING_CONDITION", "大块肉整鸡整鱼中心加热条件", "HealthIndicator", "明确食材范围；中心70℃以上，无统一烹调时间"),
        ("CKH-03", "三、保持清洁", "做饭前、处理生肉或海鲜后、接触宠物后，均应及时洗手。", "做饭前、处理生肉海鲜后及接触宠物后及时洗手。", "洗手|生肉|海鲜|宠物|清洁", "RECOMMENDS_HANDLING", "厨房关键时点洗手", "FoodHandling", "一般卫生时点，不提供消毒剂配方"),
    ])
    return {"schema_version": "1.0", "topics": topics}, {"accessed_at": "2026-12-24", "sources": audit,
        "scope": "Selected exact official short quotations, not clinical review or unrestricted redistribution permission"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.audit.exists():
        parser.error("Use new output paths")
    package, audit = assemble(args.source_dir)
    args.output.write_text(json.dumps(package, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    args.audit.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    print(len(package["topics"]), "topics", sum(len(t["facts"]) for t in package["topics"]), "facts")


if __name__ == "__main__":
    main()
