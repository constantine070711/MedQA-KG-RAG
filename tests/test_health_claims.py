"""User-requested checking, exact quote validation and topic reading isolation."""

import unittest
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app, get_health_reviewer
from src.health_claims import ExactQuoteReviewer, check_health_claims, comparison_chunks
from src.knowledge_topics import topic_reading


class RecordingReviewer:
    def __init__(self, status: str = "supported", invalid: bool = False) -> None:
        self.calls: list[Any] = []
        self.status = status
        self.invalid = invalid

    async def review(self, pairs: list[Any]) -> object:
        self.calls.append(pairs)
        return {
            "judgments": [
                {
                    "claim_id": pair["claim_id"],
                    "source_id": pair["source_id"],
                    "status": self.status,
                    "quote": "fabricated" if self.invalid else pair["excerpt"],
                    "start": 0,
                    "end": len(pair["excerpt"]),
                    "rationale": "合成依赖判断，只用于工程测试",
                }
                for pair in pairs
            ]
        }


class TestHealthClaims(unittest.IsolatedAsyncioTestCase):
    async def test_exact_unique_quote_can_locate_wrong_offsets_but_not_fabricated_or_ambiguous(
        self,
    ) -> None:
        class WrongOffsets:
            async def review(self, pairs: list[Any]) -> object:
                return {
                    "judgments": [
                        {
                            "claim_id": "C1",
                            "source_id": "S1",
                            "quote": "literal",
                            "start": 999,
                            "end": 1006,
                        }
                    ]
                }

        review = ExactQuoteReviewer(WrongOffsets())
        for excerpt, expected in (
            ("prefix literal", 7),
            ("literal literal", 999),
            ("no quoted word", 999),
        ):
            raw = await review.review(
                [{"claim_id": "C1", "source_id": "S1", "excerpt": excerpt}]
            )
            self.assertEqual(raw["judgments"][0]["start"], expected)

    def test_grouping_preserves_every_complete_quote_and_provenance(self) -> None:
        from src.knowledge_topics import topic_chunks

        grouped = comparison_chunks("高血压")
        self.assertEqual(len(grouped), 1)
        for chunk in topic_chunks("高血压"):
            self.assertIn(chunk["content"], grouped[0]["content"])
            self.assertEqual(chunk["url"], grouped[0]["url"])

    async def test_one_batch_uses_only_statement_specific_sources_and_exact_input(
        self,
    ) -> None:
        reviewer = RecordingReviewer()
        statements = ["高血压通常无症状。", "2型糖尿病症状可能不明显。"]
        result = await check_health_claims(statements, reviewer=reviewer)
        self.assertEqual(result["model_calls"], 1)
        self.assertEqual(len(reviewer.calls), 1)
        self.assertEqual(len(reviewer.calls[0]), 2)
        self.assertEqual([i["statement"] for i in result["items"]], statements)
        self.assertTrue(
            all(
                "type2" not in c["source"]["source_file"]
                for c in result["items"][0]["comparisons"]
            )
        )
        self.assertTrue(
            all(
                "hypertension" not in c["source"]["source_file"]
                for c in result["items"][1]["comparisons"]
            )
        )
        for item in result["items"]:
            for comparison in item["comparisons"]:
                self.assertIn(
                    comparison["verification"]["quote"]["text"],
                    comparison["source"]["excerpt"],
                )

    async def test_supported_conflict_insufficient_states_and_invalid_quote(
        self,
    ) -> None:
        for status in ("supported", "contradicted", "insufficient"):
            result = await check_health_claims(
                ["高血压相关说法"], reviewer=RecordingReviewer(status)
            )
            self.assertEqual(result["items"][0]["status"], status)
        invalid = await check_health_claims(
            ["高血压相关说法"], reviewer=RecordingReviewer(invalid=True)
        )
        self.assertEqual(invalid["items"][0]["status"], "unverified")

    async def test_no_material_and_missing_provider_are_not_confirmations(self) -> None:
        reviewer = RecordingReviewer()
        empty = await check_health_claims(["维生素相关说法"], reviewer=reviewer)
        self.assertEqual(empty["items"][0]["status"], "no_material")
        self.assertFalse(reviewer.calls)
        result = await check_health_claims(["高血压相关说法"])
        self.assertEqual(result["items"][0]["status"], "unverified")
        self.assertEqual(result["model_calls"], 0)

    async def test_provider_failure_stays_unverified_and_next_call_has_no_old_sources(
        self,
    ) -> None:
        class Broken:
            async def review(self, pairs: list[Any]) -> object:
                raise TimeoutError()

        result = await check_health_claims(["高血压相关说法"], reviewer=Broken())
        self.assertEqual(result["items"][0]["status"], "unverified")
        next_result = await check_health_claims(
            ["无专题资料的句子"], reviewer=RecordingReviewer()
        )
        self.assertEqual(next_result["items"][0]["comparisons"], [])

    async def test_emergency_and_personal_dose_skip_provider(self) -> None:
        reviewer = RecordingReviewer()
        result = await check_health_claims(["奶奶突然叫不醒了"], reviewer=reviewer)
        self.assertEqual(result["state"], "emergency")
        self.assertIn("120", result["message"])
        dose = await check_health_claims(["高血压药我吃几片"], reviewer=reviewer)
        self.assertEqual(dose["items"][0]["status"], "outside_scope")
        self.assertFalse(reviewer.calls)

    async def test_input_boundaries(self) -> None:
        for value in ([], [" "], ["x" * 601], ["a"] * 4):
            with self.assertRaises(ValueError):
                await check_health_claims(value)

    async def test_concrete_dose_and_personal_diagnosis_never_get_source_approval(
        self,
    ) -> None:
        reviewer = RecordingReviewer()
        result = await check_health_claims(
            ["我患有高血压", "糖尿病用量500mg"], reviewer=reviewer
        )
        self.assertEqual(
            [i["status"] for i in result["items"]], ["outside_scope", "outside_scope"]
        )
        self.assertFalse(reviewer.calls)


class TestTopicReading(unittest.TestCase):
    def test_curated_explanations_keep_all_facts_limits_and_exact_relation_quote(
        self,
    ) -> None:
        result = topic_reading("高血压是什么")
        self.assertEqual(len(result["topics"]), 1)
        topic = result["topics"][0]
        self.assertEqual(len(topic["facts"]), 3)
        self.assertIn("美国", topic["scope"])
        self.assertIn("不表示必然", result["relations"][0]["meaning"])
        self.assertEqual(result["relations"][0]["quote"], topic["facts"][2]["quote"])

    def test_unmatched_personal_and_emergency_have_no_curated_view(self) -> None:
        for question in ("普通感冒", "高血压我吃几片", "高血压患者突然叫不醒了"):
            self.assertEqual(topic_reading(question)["topics"], [])
        data = topic_reading("2型糖尿病")
        data["topics"][0]["facts"][0]["quote"] = "changed"
        self.assertNotEqual(
            topic_reading("2型糖尿病")["topics"][0]["facts"][0]["quote"], "changed"
        )


class TestHealthAPI(unittest.TestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.pop(get_health_reviewer, None)

    def test_explicit_request_without_global_enable_and_validation(self) -> None:
        app.dependency_overrides[get_health_reviewer] = lambda: RecordingReviewer()
        with (
            TestClient(app) as client,
            patch.dict("os.environ", {"CLAIM_VERIFICATION_ENABLED": "false"}),
        ):
            response = client.post(
                "/api/health-claims/check", json={"statements": ["高血压相关说法"]}
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["model_calls"], 1)
            for values in ([], [""], ["a"] * 4, ["a" * 601]):
                self.assertEqual(
                    client.post(
                        "/api/health-claims/check", json={"statements": values}
                    ).status_code,
                    422,
                )
            topics = client.post("/api/topics", json={"question": "高血压"})
            self.assertEqual(topics.status_code, 200)
            self.assertEqual(len(topics.json()["topics"]), 1)
