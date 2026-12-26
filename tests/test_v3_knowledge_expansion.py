"""Product entry point regressions for the family health and general routes."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from src.health_claims import comparison_chunks
from src.knowledge_topics import topic_chunks
from src.question_domain import classify_domain


class TestExpansionContracts(unittest.TestCase):
    def test_applicability_followup_keeps_prior_nutrition_topic(self) -> None:
        from src.question_domain import resolve_follow_up

        context = (
            "用户问题：盐和钠的质量怎么换算？\n"
            "助手回答：盐的质量约等于钠的质量乘以2.5。"
        )
        resolved = resolve_follow_up("这条结论适用于哪些人？", context)

        assert resolved.startswith("盐和钠的质量怎么换算？\n")
        assert "这条结论适用于哪些人？" in resolved

    def test_health_comparison_uses_real_topic_identifiers(self) -> None:
        grouped = comparison_chunks("睡眠和2型糖尿病资料")
        assert {row["file_path"] for row in grouped} == {
            "topic/healthy-sleep-excerpts.md",
            "topic/type2-diabetes-excerpts.md",
        }
        assert "Turning off electronic devices" in next(
            c["content"] for c in grouped if c["topic_id"] == "healthy-sleep"
        )

    def test_adult_topic_does_not_apply_to_children(self) -> None:
        assert not topic_chunks("儿童每周应该运动多久？")

    def test_ranked_sleep_passage_uses_the_relevant_alias(self) -> None:
        chunks = topic_chunks("睡前刷手机应该注意什么？")
        assert [c["chunk_id"] for c in chunks] == ["topic-SLP-02"]

    def test_medical_intent_takes_priority_over_technical_clues(self) -> None:
        assert (
            classify_domain(
                "帮我写 Python，顺便说一下用药剂量",
                safety_level="safe",
                medical=False,
                family=False,
            )
            == "medical"
        )


class TestExpansionAgent(unittest.IsolatedAsyncioTestCase):
    async def test_general_does_not_retrieve_or_add_medical_guidance(self) -> None:
        from src.agent import MedQAAgent

        general = AsyncMock(return_value="打开路由器管理页，找到无线网络设置。")
        engine = SimpleNamespace(
            query_with_context=AsyncMock(side_effect=AssertionError("LightRAG called"))
        )
        graph = Mock(spec=[])
        result = await MedQAAgent(
            engine=engine, retriever=graph, direct_generate=general
        ).run("家里的无线路由器怎么设置 WiFi？")
        assert result["domain"] == "general"
        assert result["reliability_decision"]["reason_code"] == "GENERAL_ANSWER"
        assert not result["fused_context"]["evidence"]
        assert "医生" not in result["answer"]
        general.assert_awaited_once()
        engine.query_with_context.assert_not_called()
        assert not graph.mock_calls

    async def test_mixed_question_keeps_health_evidence_and_general_instruction(
        self,
    ) -> None:
        from src.agent import MedQAAgent

        generate = AsyncMock(
            return_value=(
                "CDC 的睡眠习惯建议包括睡前至少 30 分钟关掉电子设备 [来源: topic/SLP-02.md]。"
                "手机闹钟可在时钟应用中添加。"
            )
        )
        result = await MedQAAgent(direct_generate=generate, family_graph=False).run(
            "睡前看手机有什么建议？顺便告诉我怎么设置手机闹钟。"
        )
        assert result["domain"] == "mixed"
        assert "分别回答两部分" in generate.await_args.args[1]
        assert "Turning off electronic devices" in generate.await_args.args[1]
        assert any(
            c["source_file"] == "topic/SLP-02.md"
            for c in result["answer_evidence"]["sources"]
        )
        assert "闹钟" in result["answer"]

    async def test_follow_up_uses_prior_question_and_degrades_to_document(self) -> None:
        from src.agent import MedQAAgent

        class UnavailableGraph:
            @property
            def conn(self) -> None:
                raise ConnectionError("isolated fixture")

        generate = AsyncMock(
            return_value="CDC 建议每天在相同的时间上床和起床 [来源: topic/SLP-01.md]。"
        )
        result = await MedQAAgent(
            retriever=UnavailableGraph(), direct_generate=generate
        ).run(
            "那起床时间呢？",
            "用户问题：怎么改善睡眠？\n助手回答：可以了解日常作息。",
        )
        assert result["domain"] == "family_health"
        assert result["neo4j_unavailable"]
        assert "Going to bed and getting up" in generate.await_args.args[1]
        assert {c["source_file"] for c in result["answer_evidence"]["sources"]} == {
            "topic/SLP-01.md"
        }

    async def test_general_generation_still_passes_answer_safety(self) -> None:
        from src.agent import MedQAAgent

        generate = AsyncMock(return_value="请服用阿司匹林 300 mg，每日 3 次。")
        result = await MedQAAgent(direct_generate=generate).run("怎么写 Python 脚本？")
        assert "300 mg" not in result["answer"]
        assert (
            result["reliability_decision"]["reason_code"] == "UNSAFE_ANSWER_REPLACEMENT"
        )
