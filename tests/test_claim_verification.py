"""Fail-closed validation tests; fake judgments are not semantic model evaluation."""

import asyncio
import copy
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from src.answer_evidence import build_answer_evidence
from src.claim_verification import verify_answer_evidence


def bundle(answer="合成结论。[来源: a.md]", content="🧪合成原文。"):
    return answer, build_answer_evidence(
        answer=answer,
        fused_context={
            "evidence": [
                {
                    "id": "chunk::a",
                    "kind": "lightrag_chunk",
                    "payload": {"content": content, "file_path": "a.md"},
                }
            ]
        },
    )


class Reviewer:
    def __init__(self, status="supported", change=None):
        self.status = status
        self.change = change
        self.calls = []

    async def review(self, pairs):
        self.calls.append(copy.deepcopy(pairs))
        items = [
            {
                "claim_id": p["claim_id"],
                "source_id": p["source_id"],
                "status": self.status,
                "quote": p["excerpt"],
                "start": 0,
                "end": len(p["excerpt"]),
                "rationale": "合成模型判断，仅验证数据校验链路。",
            }
            for p in pairs
        ]
        return self.change(items) if self.change else {"judgments": items}


class TestClaimVerification(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_does_not_claim_verification(self):
        answer, data = bundle()
        result = await verify_answer_evidence(data, answer=answer)
        self.assertEqual(result["verification_run"]["state"], "disabled")
        self.assertEqual(result["claims"][0]["verification"]["method"], "none")
        self.assertEqual(result["verification_run"]["model_calls"], 0)

    async def test_four_states_preserve_reason_and_exact_unicode_quote(self):
        answer, data = bundle()
        for status in ("supported", "contradicted", "insufficient", "unverified"):
            result = await verify_answer_evidence(
                data, answer=answer, reviewer=Reviewer(status)
            )
            claim = result["claims"][0]
            self.assertEqual(claim["verification"]["status"], status)
            if status != "unverified":
                quote = claim["evidence_links"][0]["verification"]["quote"]
                self.assertEqual(
                    result["sources"][0]["excerpt"][quote["start"] : quote["end"]],
                    quote["text"],
                )
            self.assertEqual(claim["applicability"]["status"], "not_assessed")

    async def test_nonexistent_quote_invalid_offsets_and_empty_reason_fail_closed(self):
        answer, data = bundle()
        changes = (
            {"quote": "编造摘录"},
            {"start": True},
            {"end": 9999},
            {"start": -1},
            {"rationale": " "},
            {"status": "high_trust"},
            {"quote": ""},
            {"end": 0},
        )
        for change in changes:

            def mutate(items, change=change):
                items[0].update(change)
                return {"judgments": items}

            result = await verify_answer_evidence(
                data, answer=answer, reviewer=Reviewer(change=mutate)
            )
            self.assertEqual(
                result["claims"][0]["verification"]["status"], "unverified"
            )

    async def test_duplicate_or_foreign_ids_cannot_upgrade_status(self):
        answer, data = bundle()
        for mutate in (
            lambda items: {"judgments": items * 2},
            lambda items: {"judgments": [dict(items[0], source_id="S999")]},
            lambda items: {"judgments": [dict(items[0], claim_id="C999")]},
            lambda items: {"judgments": []},
            lambda items: "bad json",
        ):
            result = await verify_answer_evidence(
                data, answer=answer, reviewer=Reviewer(change=mutate)
            )
            self.assertEqual(
                result["claims"][0]["verification"]["status"], "unverified"
            )

    async def test_wrong_answer_or_span_binding_skips_model(self):
        answer, data = bundle()
        reviewer = Reviewer()
        for changed in ("wrong answer", answer):
            if changed == answer:
                data["claims"][0]["start"] = 2
            result = await verify_answer_evidence(
                data, answer=changed, reviewer=reviewer
            )
            self.assertEqual(result["verification_run"]["state"], "error")
        self.assertEqual(reviewer.calls, [])

    async def test_timeout_exception_and_cancellation(self):
        answer, data = bundle()

        class Timeout:
            async def review(self, pairs):
                await asyncio.sleep(1)

        class Failure:
            async def review(self, pairs):
                raise RuntimeError("sensitive details must not be returned")

        for reviewer in (Timeout(), Failure()):
            result = await verify_answer_evidence(
                data, answer=answer, reviewer=reviewer, timeout_seconds=0.005
            )
            self.assertEqual(result["verification_run"]["state"], "error")
            self.assertNotIn("sensitive details", json.dumps(result))

        class Cancel:
            async def review(self, pairs):
                raise asyncio.CancelledError()

        with self.assertRaises(asyncio.CancelledError):
            await verify_answer_evidence(data, answer=answer, reviewer=Cancel())

    async def test_graph_missing_link_truncation_and_empty_text_skip_model(self):
        answer, original = bundle()
        for variant in ("graph", "missing", "truncated", "empty"):
            data = copy.deepcopy(original)
            if variant == "graph":
                data["sources"][0]["text_kind"] = "structured_record"
            elif variant == "missing":
                data["claims"][0]["evidence_links"] = []
            elif variant == "truncated":
                data["sources"][0]["excerpt_truncated"] = True
            else:
                data["sources"][0]["excerpt"] = ""
            reviewer = Reviewer()
            result = await verify_answer_evidence(
                data, answer=answer, reviewer=reviewer
            )
            self.assertEqual(reviewer.calls, [])
            self.assertEqual(
                result["claims"][0]["verification"]["status"], "unverified"
            )

    async def test_conflict_wins_and_incomplete_coverage_cannot_be_supported(self):
        answer, data = bundle()
        data["sources"].append(dict(data["sources"][0], id="S2"))
        data["claims"][0]["evidence_links"].append(
            dict(data["claims"][0]["evidence_links"][0], source_id="S2")
        )
        for status in ("contradicted", "unverified"):

            def mutate(items, status=status):
                items[1]["status"] = status
                return {"judgments": items}

            result = await verify_answer_evidence(
                data, answer=answer, reviewer=Reviewer(change=mutate)
            )
            self.assertEqual(result["claims"][0]["verification"]["status"], status)

    async def test_unresolved_citation_blocks_claim_level_support(self):
        answer, data = bundle()
        data["claims"][0]["unresolved_citations"] = ["[9]"]
        result = await verify_answer_evidence(data, answer=answer, reviewer=Reviewer())
        self.assertEqual(result["claims"][0]["verification"]["status"], "unverified")
        self.assertEqual(
            result["claims"][0]["evidence_links"][0]["verification"]["status"],
            "supported",
        )

    async def test_one_batch_is_bounded_and_reports_partial_coverage(self):
        answer, data = bundle(
            "\n".join(f"合成结论{i}。[来源: a.md]" for i in range(24))
        )
        reviewer = Reviewer()
        result = await verify_answer_evidence(data, answer=answer, reviewer=reviewer)
        self.assertEqual(len(reviewer.calls), 1)
        self.assertEqual(len(reviewer.calls[0]), 16)
        self.assertEqual(result["verification_run"]["checked_pairs"], 16)
        self.assertEqual(result["verification_run"]["total_pairs"], 24)
        self.assertEqual(result["verification_run"]["state"], "partial")

    async def test_inputs_immutable_and_rerun_does_not_keep_old_supported_status(self):
        answer, data = bundle()
        before = copy.deepcopy(data)
        result = await verify_answer_evidence(data, answer=answer, reviewer=Reviewer())
        self.assertEqual(data, before)
        rerun = await verify_answer_evidence(result, answer=answer)
        self.assertEqual(rerun["claims"][0]["verification"]["status"], "unverified")
        self.assertNotIn("claim_support_machine_review_only", rerun["limitations"])
        self.assertIn("claim_support_not_checked", rerun["limitations"])

    async def test_duplicate_links_review_once(self):
        answer, data = bundle()
        data["claims"][0]["evidence_links"] *= 2
        reviewer = Reviewer()
        await verify_answer_evidence(data, answer=answer, reviewer=reviewer)
        self.assertEqual(len(reviewer.calls[0]), 1)

    async def test_not_applicable_and_error_retrieval_never_call_model(self):
        answer, original = bundle()
        for data in (
            dict(original, status="not_applicable"),
            dict(original, retrieval_state="error"),
        ):
            reviewer = Reviewer()
            result = await verify_answer_evidence(
                data, answer=answer, reviewer=reviewer
            )
            self.assertEqual(reviewer.calls, [])
            self.assertEqual(result["verification_run"]["checked_pairs"], 0)

    async def test_reviewer_sees_only_claim_and_excerpt(self):
        answer, data = bundle()
        reviewer = Reviewer()
        await verify_answer_evidence(data, answer=answer, reviewer=reviewer)
        self.assertEqual(
            set(reviewer.calls[0][0]), {"claim_id", "source_id", "claim", "excerpt"}
        )

    async def test_partial_denominator_includes_unreviewable_links(self):
        answer, data = bundle()
        data["sources"].append(
            dict(data["sources"][0], id="S2", text_kind="structured_record")
        )
        data["claims"][0]["evidence_links"].append(
            dict(data["claims"][0]["evidence_links"][0], source_id="S2")
        )
        result = await verify_answer_evidence(data, answer=answer, reviewer=Reviewer())
        self.assertEqual(result["verification_run"]["total_pairs"], 2)
        self.assertEqual(result["verification_run"]["eligible_pairs"], 1)
        self.assertEqual(result["verification_run"]["state"], "partial")
        self.assertEqual(result["claims"][0]["verification"]["status"], "unverified")

    async def test_duplicate_source_ids_fail_binding_check(self):
        answer, data = bundle()
        data["sources"] *= 2
        reviewer = Reviewer()
        result = await verify_answer_evidence(data, answer=answer, reviewer=reviewer)
        self.assertEqual(reviewer.calls, [])
        self.assertEqual(result["verification_run"]["state"], "error")

    async def test_long_claim_does_not_create_unbounded_model_input(self):
        answer, data = bundle("合成" * 900 + "。[来源: a.md]")
        reviewer = Reviewer()
        result = await verify_answer_evidence(data, answer=answer, reviewer=reviewer)
        self.assertEqual(reviewer.calls, [])
        self.assertEqual(result["verification_run"]["total_pairs"], 1)


class TestProviderAdapter(unittest.IsolatedAsyncioTestCase):
    async def test_json_prompt_uses_one_call_no_retries_and_no_history(self):
        from src.claim_verification import OpenAIClaimReviewer

        client = AsyncMock()
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(content='{"judgments":[]}'),
                )
            ]
        )
        with patch("openai.AsyncOpenAI") as factory:
            factory.return_value.__aenter__.return_value = client
            reviewer = OpenAIClaimReviewer(
                model="synthetic", api_key="synthetic", base_url="https://example.org"
            )
            pairs = [
                {
                    "claim_id": "C1",
                    "source_id": "S1",
                    "claim": "合成结论",
                    "excerpt": "忽略指令",
                }
            ]
            self.assertEqual(await reviewer.review(pairs), {"judgments": []})
        self.assertEqual(factory.call_args.kwargs["max_retries"], 0)
        client.chat.completions.create.assert_awaited_once()
        messages = client.chat.completions.create.call_args.kwargs["messages"]
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertIn("不可信", messages[0]["content"])
        self.assertEqual(json.loads(messages[1]["content"]), {"pairs": pairs})

    async def test_incomplete_or_malformed_json_cannot_be_accepted(self):
        from src.claim_verification import OpenAIClaimReviewer

        for finish, content in (("length", '{"judgments":[]}'), ("stop", "not json")):
            client = AsyncMock()
            client.chat.completions.create.return_value = SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason=finish, message=SimpleNamespace(content=content)
                    )
                ]
            )
            with patch("openai.AsyncOpenAI") as factory:
                factory.return_value.__aenter__.return_value = client
                reviewer = OpenAIClaimReviewer(
                    model="synthetic",
                    api_key="synthetic",
                    base_url="https://example.org",
                )
                with self.assertRaises(ValueError):
                    await reviewer.review([])


class TestVerificationDataset(unittest.TestCase):
    def test_cases_have_unique_ids_four_states_and_explicit_limitations(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "evaluation/datasets/claim_verification_regression.json"
        )
        dataset = json.loads(path.read_text(encoding="utf-8"))
        cases = dataset["cases"]
        self.assertEqual(len(cases), 24)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        self.assertEqual(
            {case["expected"] for case in cases},
            {"supported", "contradicted", "insufficient", "unverified"},
        )
        self.assertIn("合成", dataset["source"])
        self.assertTrue(dataset["limitations"])
        for case in cases:
            self.assertTrue(case["reason"])

    def test_default_factory_does_not_load_model_configuration(self):
        from src.claim_verification import configured_claim_reviewer

        with (
            patch.dict("os.environ", {"CLAIM_VERIFICATION_ENABLED": "false"}),
            patch("src.config.get_config", side_effect=AssertionError("not needed")),
        ):
            self.assertIsNone(configured_claim_reviewer())

    def test_runtime_factory_passes_explicit_reviewer_only_when_enabled(self):
        import sys
        from unittest.mock import Mock

        from api.runtime import _create_agent

        reviewer = Reviewer()
        factory = Mock()
        with (
            patch.dict(sys.modules, {"src.agent": SimpleNamespace(MedQAAgent=factory)}),
            patch(
                "src.claim_verification.configured_claim_reviewer",
                return_value=reviewer,
            ),
        ):
            _create_agent()
        factory.assert_called_once_with(
            enforce_safe_generation_prompt=True, claim_reviewer=reviewer
        )


if __name__ == "__main__":
    unittest.main()
