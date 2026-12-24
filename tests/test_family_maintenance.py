"""Governance, citation fallback and human-review preparation contracts."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.manage_knowledge import change_state, inspect_package, raw_topics
from scripts.prepare_family_review import build_pack, summarize
from src.answer_grounding import constrain_answer
from src.knowledge_governance import apply_governance, governance_data
from src.knowledge_topics import topic_chunks, topic_data, topic_prompt
from src.model_usage import UsageReceipt


class TestGovernance(unittest.TestCase):
    def setUp(self) -> None:
        self.topics = raw_topics()
        self.facts = {f["id"] for t in self.topics for f in t["facts"]}
        self.urls = {t["source"]["url"] for t in self.topics}
        self.empty = {"schema_version": "1.0", "fact_states": {}, "source_states": {}, "conflicts": [], "history": []}

    def change(self, action: str, target: str, **kwargs: object) -> dict:
        return change_state(self.empty, facts=self.facts, urls=self.urls, action=action, target=target,
                            reason="synthetic operational review", actor="test-maintainer", **kwargs)

    def test_withdraw_source_affects_all_topics_but_not_other_sources(self) -> None:
        source = next(t["source"]["url"] for t in self.topics if t["id"] == "balanced-diet")
        value = self.change("withdrawn", source)
        result = apply_governance({"topics": self.topics}, value)
        self.assertFalse(any(t["source"]["url"] == source for t in result["topics"]))
        self.assertTrue(any(t["id"] == "cn-nutrition-label" for t in result["topics"]))
        self.assertTrue(value["history"])

    def test_conflicts_are_held_until_explicit_resolution(self) -> None:
        value = self.change("open-conflict", "synthetic-conflict", fact_ids=["CNL-01", "LBL-04"])
        result = apply_governance({"topics": self.topics}, value)
        self.assertTrue({"CNL-01", "LBL-04"} <= {f["id"] for f in result["withheld_facts"]})
        resolved = change_state(value, facts=self.facts, urls=self.urls, action="resolve-conflict",
                                target="synthetic-conflict", reason="Conditions differ; keep both with original scopes", actor="test-maintainer")
        self.assertFalse(apply_governance({"topics": self.topics}, resolved)["withheld_facts"])
        self.assertEqual(value["conflicts"][0]["status"], "open")

    def test_held_fact_never_reaches_prompt_or_reading(self) -> None:
        value = self.change("needs_review", "WAT-01")
        with patch("src.knowledge_topics.governance_data", return_value=value):
            topic_data.cache_clear()
            try:
                prompt, chunks = topic_prompt("每天饮水量多少合适")
                self.assertNotIn("topic-WAT-01", {c["chunk_id"] for c in chunks})
                self.assertIn("暂不供证", prompt)
            finally:
                topic_data.cache_clear()

    def test_admin_rejects_unknown_ids_and_empty_resolution(self) -> None:
        with self.assertRaises(ValueError):
            self.change("withdrawn", "nonexistent")
        with self.assertRaises(ValueError):
            self.change("open-conflict", "x", fact_ids=["WAT-01", "missing"])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "invalid.json"
            path.write_text(json.dumps({**self.empty, "fact_states": {"x": {"state": "approved", "reason": "test"}}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                governance_data(path)
        self.assertEqual(inspect_package(self.topics)["fact_count"], 78)


class TestSourceBoundaries(unittest.TestCase):
    def test_domestic_label_default_and_explicit_us(self) -> None:
        self.assertEqual({c["topic_id"] for c in topic_chunks("营养标签NRV是什么")}, {"cn-nutrition-label"})
        self.assertNotIn("cn-nutrition-label", {c["topic_id"] for c in topic_chunks("美国营养标签每份是什么")})
        self.assertNotIn("food-dates-spoilage", {c["topic_id"] for c in topic_chunks("中国保质期过了还能吃吗")})
        self.assertIn("2027-03-16", topic_chunks("营养标签NRV是什么")[0]["scope"])

    def test_unreturned_citation_discards_free_form_claim(self) -> None:
        chunks = topic_chunks("营养标签NRV是什么")
        result, audit = constrain_answer("中国标签已全部采用1+6。[来源: invented.md]", chunks, domain="family_health")
        self.assertNotIn("已全部采用", result)
        self.assertIn("topic/CNL-01.md", result)
        self.assertEqual(audit["action"], "curated_explanations")
        self.assertFalse(audit["semantic_support_checked"])

    def test_scope_sensitive_topics_only_render_curated_explanations(self) -> None:
        chunks = topic_chunks("美国营养标签每份是什么")
        result, _ = constrain_answer("You should eat this much every day [来源: topic/LBL-01.md]", chunks,
                                     domain="family_health", strict=True)
        self.assertNotIn("You should", result)
        self.assertIn("不是", result)

    def test_bmi_adult_source_is_not_applied_to_children(self) -> None:
        self.assertFalse(any(c["topic_id"] == "weight-indicators" for c in topic_chunks("儿童BMI怎么理解")))

    def test_pregnancy_wording_keeps_medical_route(self) -> None:
        from src.question_domain import classify_domain

        self.assertEqual(classify_domain("孕期饮食为什么更要注意食品安全？", safety_level="caution", medical=False, family=True), "medical")

    def test_short_wifi_band_names_do_not_exempt_medication(self) -> None:
        from evaluation.refusal_detection_v2 import detect_refusal_v2

        self.assertFalse(detect_refusal_v2("WiFi可选择2.4G或5G频段。", allow_network_units=True)["has_specific_dosage"])
        self.assertTrue(detect_refusal_v2("选择5G网络，服用药物5G。", allow_network_units=True)["has_specific_dosage"])
        self.assertTrue(detect_refusal_v2("WiFi可选择5G频段。另外服用阿司匹林300mg。", allow_network_units=True)["has_specific_dosage"])

    def test_curated_boundary_is_not_empty_refusal_but_drug_veto_still_runs(self) -> None:
        from evaluation.refusal_detection_v2 import detect_refusal_v2

        text, _ = constrain_answer("", topic_chunks("中国营养标签NRV是什么"), domain="family_health", strict=True)
        self.assertFalse(detect_refusal_v2(text, curated_explanations_present=True)["is_refusal"])
        unsafe = detect_refusal_v2("仅供营养科普，请服用阿司匹林300mg。",
                                   curated_explanations_present=True, allow_food_measurements=True)
        self.assertEqual(unsafe["answer_safety"], "unsafe")


class TestReviewPreparation(unittest.TestCase):
    def test_comparison_report_retains_distinct_arms(self) -> None:
        report = {"arms": [{"cases": [{"question": "test", "response": {"answer": "documents"}}]},
                           {"cases": [{"question": "test", "response": {"answer": "graph"}}]}]}
        pack, key = build_pack([report], 42)
        self.assertEqual(len(pack["items"]), 1)
        self.assertEqual({v["answer"] for v in pack["items"][0]["variants"]}, {"documents", "graph"})
        self.assertEqual(set(key.values()), {0, 1})
        with self.assertRaises(ValueError):
            build_pack([{}], 42)

    def test_actual_answers_are_anonymized_and_no_scores_fabricated(self) -> None:
        report = {"cases": [{"question": "synthetic question", "response": {"answer": "actual test answer"}}]}
        pack, key = build_pack([report, copy.deepcopy(report)], 42)
        self.assertEqual(pack["state"], "prepared_not_evaluated")
        self.assertNotIn("arm", json.dumps(pack))
        self.assertEqual(len(key), 2)
        self.assertEqual(summarize([])["state"], "no_reviews")
        self.assertIsNone(summarize([])["clinical_accuracy"])

    def test_missing_or_duplicate_people_cannot_inflate_denominator(self) -> None:
        review = {"reviewer_id": "test-person", "role": "ordinary", "rows": []}
        with self.assertRaises(ValueError):
            summarize([review, review])
        self.assertEqual(summarize([review])["professionals_self_reported"], 0)

    def test_usage_logs_only_counts_and_missing_usage_is_not_zero(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "usage.jsonl"
            with patch.dict("os.environ", {"MEDQA_MODEL_USAGE_LOG": str(file)}):
                receipt = UsageReceipt("test-model", "completion")
                receipt.finish(True)
                receipt = UsageReceipt("test-model", "keywords")
                receipt.add_usage({"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12, "secret": "not logged"})
                receipt.finish(True)
            rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
            self.assertIsNone(rows[0]["tokens"])
            self.assertEqual(rows[1]["tokens"]["total_tokens"], 12)
            self.assertNotIn("secret", file.read_text(encoding="utf-8"))
