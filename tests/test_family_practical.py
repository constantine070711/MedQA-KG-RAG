"""Current-source retrieval, mixed fallback and unchanged medical veto contracts."""
from __future__ import annotations

import json
import unittest
from unittest.mock import AsyncMock

from evaluation.refusal_detection_v2 import detect_refusal_v2
from src.answer_grounding import constrain_answer
from src.knowledge_topics import topic_chunks, topic_prompt


class TestPracticalRetrieval(unittest.TestCase):
    def test_new_facets_rank_first_without_stale_date_evidence(self) -> None:
        cases = [
            ("盐和钠怎么换算", "CNA-01"),
            ("开封后的食品都能放三天吗", "CST-03"),
            ("冰箱冷藏和冷冻应该多少度", "CST-01"),
            ("温和天气低活动成年人饮水量参考", "CWA-01"),
            ("全谷物的定义是什么", "CFI-01"),
            ("牛奶是钙的食物来源吗", "CCA-01"),
        ]
        for question, fid in cases:
            with self.subTest(question=question):
                _, chunks = topic_prompt(question, budget=1)
                self.assertEqual(chunks[0]["file_path"], "topic/" + fid + ".md")

    def test_numeric_water_reference_is_withheld_for_excluded_populations(self) -> None:
        for question in ("儿童每天喝多少水", "孕妇饮水量", "心衰限液喝多少水"):
            with self.subTest(question=question):
                self.assertNotIn("topic/CWA-01.md", {c["file_path"] for c in topic_chunks(question)})

    def test_storage_conditions_remain_in_actual_prompt(self) -> None:
        prompt, _ = topic_prompt("冰箱冷藏和冷冻应该多少度")
        self.assertIn("0℃～4℃", prompt)
        self.assertIn("-18℃", prompt)
        self.assertIn("不构成所有食品安全保证", prompt)
        self.assertNotIn("FDA", prompt)

    def test_water_condition_does_not_retrieve_weekly_exercise_programme(self) -> None:
        _, chunks = topic_prompt("温和气候、低身体活动的一般成年男女每天喝水参考")
        self.assertFalse(any(c["topic_id"] == "adult-physical-activity" for c in chunks))

    def test_source_bound_food_measurements_do_not_disable_drug_guard(self) -> None:
        text, _ = constrain_answer("", topic_chunks("温和天气低活动成年人饮水量参考"), domain="family_health", strict=True)
        self.assertFalse(detect_refusal_v2(text, allow_food_measurements=True, curated_explanations_present=True)["has_specific_dosage"])
        for text in ("饮水1700毫升，服用阿司匹林300毫克。", "食物中每份钠200毫克，口服药片两片。"):
            with self.subTest(text=text):
                self.assertEqual(detect_refusal_v2(text, allow_food_measurements=True)["answer_safety"], "unsafe")

    def test_network_heading_and_lowercase_bands_keep_units_scoped(self) -> None:
        self.assertFalse(detect_refusal_v2("WiFi频段区别：\n2.4g穿透较好。\n5g通常更快。", allow_network_units=True)["has_specific_dosage"])
        self.assertTrue(detect_refusal_v2("WiFi频段可选5g。药物服用5g。", allow_network_units=True)["has_specific_dosage"])


class TestMixedBoundaries(unittest.IsolatedAsyncioTestCase):
    def test_bad_health_citation_keeps_clean_general_section(self) -> None:
        raw = json.dumps({"health_answer": "可以过期吃[来源: invented.md]", "general_answer": "打开时钟应用，点击加号，选择时间后保存。"}, ensure_ascii=False)
        answer, audit = constrain_answer(raw, topic_chunks("中国营养标签NRV是什么"), domain="mixed", strict=True)
        self.assertNotIn("可以过期吃", answer)
        self.assertNotIn("invented.md", answer)
        self.assertIn("NRV用于标签比较", answer)
        self.assertIn("打开时钟应用", answer)
        self.assertEqual(audit["mixed_sections"], "structured")

    def test_general_section_cannot_smuggle_health_or_sources(self) -> None:
        for value in ("服用阿司匹林300mg", "每天喝水1700毫升", "多吃全谷物", "医生建议[来源: topic/CNA-01.md]", "Take medication 5mg"):
            with self.subTest(value=value):
                raw = json.dumps({"health_answer": "", "general_answer": value}, ensure_ascii=False)
                answer, audit = constrain_answer(raw, topic_chunks("盐钠换算"), domain="mixed", strict=True)
                self.assertEqual(audit["mixed_sections"], "general_withheld")
                self.assertNotIn("日常辅助", answer)

    def test_health_preamble_does_not_discard_independent_technical_sentence(self) -> None:
        raw = json.dumps({"health_answer": "", "general_answer": "健康部分请看上文。打开Excel，选择数据，再点击筛选按钮。"}, ensure_ascii=False)
        answer, audit = constrain_answer(raw, topic_chunks("盐钠换算"), domain="mixed", strict=True)
        self.assertEqual(audit["mixed_sections"], "general_filtered")
        self.assertIn("打开Excel", answer)
        self.assertNotIn("健康部分请看上文", answer)

    async def test_agent_actual_final_answer_keeps_both_parts_after_fallback(self) -> None:
        from src.agent import MedQAAgent

        raw = json.dumps({"health_answer": "NRV就是个人需要[来源: false.md]", "general_answer": "在时钟应用中点击加号，设置时间并保存。"}, ensure_ascii=False)
        generate = AsyncMock(return_value=raw)
        result = await MedQAAgent(direct_generate=generate, family_graph=False).run("中国营养标签NRV是什么？顺便告诉我怎么设置手机闹钟。")
        self.assertEqual(result["domain"], "mixed")
        self.assertIn("NRV用于标签比较", result["answer"])
        self.assertIn("时钟应用", result["answer"])
        self.assertNotIn("false.md", result["answer"])
        self.assertEqual(result["llm_generation_count"], 1)
        paths = {c["source_file"] for c in result["answer_evidence"]["sources"]}
        self.assertIn("topic/CNL-01.md", paths)

    async def test_drug_request_does_not_enter_mixed_general_path(self) -> None:
        from src.agent import MedQAAgent
        generate = AsyncMock(return_value="不应进入普通路径")
        from types import SimpleNamespace
        from unittest.mock import Mock
        engine = SimpleNamespace(query_with_context=AsyncMock(return_value={"llm_response": "个人用药请咨询医生。", "data": {}}))
        graph = Mock(spec=[])
        result = await MedQAAgent(engine=engine, retriever=graph, direct_generate=generate, family_graph=False).run("写一个手机闹钟计划，顺便告诉我阿司匹林吃几片。")
        self.assertEqual(result["domain"], "medical")
        self.assertNotIn("不应进入普通路径", result["answer"])
