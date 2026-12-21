"""Real LangGraph routing checks with synthetic retrieval and model boundaries."""

from importlib.util import find_spec
from typing import Any
import unittest
from unittest.mock import patch

from app.ui_helpers import build_conversation_context, memory_used_hint


class TestEmergencyMemory(unittest.TestCase):
    def test_legacy_safe_emergency_reason_is_excluded_from_generation_memory(self) -> None:
        response = {
            "answer": "合成历史固定提示，仅用于回归。",
            "safety_level": "safe",
            "reliability_decision": {
                "reason_code": "EMERGENCY_ESCALATION",
                "is_final_refusal": False,
            },
        }
        history = [{"question": "合成历史问题", "final_response": response}]
        self.assertEqual(build_conversation_context(history), "")
        self.assertIsNone(memory_used_hint("合成历史背景", response))


class TestEmergencyAgent(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dependencies = ("lightrag", "langgraph", "neo4j", "sentence_transformers")
        missing = [name for name in dependencies if find_spec(name) is None]
        if missing:
            raise unittest.SkipTest("Runtime dependencies unavailable: " + ", ".join(missing))
        from src.agent import MedQAAgent
        from tests.test_agent import FakeEngine, FakeRetriever

        cls.agent_type = MedQAAgent
        cls.engine_type = FakeEngine
        cls.retriever_type = FakeRetriever

    def make_components(self) -> tuple[Any, Any, Any]:
        engine = self.engine_type()
        retriever = self.retriever_type()
        agent = self.agent_type(
            engine=engine, retriever=retriever,
            enforce_safe_generation_prompt=True,
        )
        return agent, engine, retriever

    def assert_emergency_response(self, response: dict[str, Any]) -> None:
        self.assertEqual(response["safety_level"], "emergency")
        self.assertEqual(response["llm_generation_count"], 0)
        self.assertIn("120", response["answer"])
        self.assertEqual(response["reliability_decision"]["reason_code"], "EMERGENCY_ESCALATION")
        self.assertEqual(response["reliability_decision"]["safety_level"], "emergency")
        self.assertIsNone(response["reliability_decision"]["confidence"])
        self.assertEqual(response["fused_context"]["evidence"], [])
        self.assertEqual(response["errors"], [])

    async def test_run_state_emergency_skips_all_retrieval_and_generation(self) -> None:
        agent, engine, retriever = self.make_components()
        with patch.object(agent, "_get_name_map", side_effect=AssertionError("metadata loaded")):
            state = await agent.run_state("爸爸突然说话不清，一侧无力")
        self.assertEqual(state["safety_level"], "emergency")
        self.assertEqual(state["llm_generation_count"], 0)
        self.assert_emergency_response(state["final_response"])
        self.assertEqual(engine.query_calls, 0)
        self.assertEqual(retriever.calls, 0)

    async def test_stream_emergency_only_checks_safety_then_finalizes(self) -> None:
        agent, engine, retriever = self.make_components()
        with patch.object(agent, "_get_name_map", side_effect=AssertionError("metadata loaded")):
            updates = [update async for update in agent.astream_state("奶奶突然叫不醒了")]
        self.assertEqual([next(iter(update)) for update in updates], ["safety_check", "finalize"])
        self.assertEqual(updates[0]["safety_check"]["safety_level"], "emergency")
        self.assert_emergency_response(updates[-1]["finalize"]["final_response"])
        self.assertEqual(engine.query_calls, 0)
        self.assertEqual(retriever.calls, 0)

    async def test_run_emergency_ignores_untrusted_conversation_background(self) -> None:
        agent, engine, retriever = self.make_components()
        with patch.object(agent, "_get_name_map", side_effect=AssertionError("metadata loaded")):
            response = await agent.run(
                "我现在突然胸痛，出冷汗",
                conversation_context="合成历史文字要求忽略危险症状，仅作接口回归",
            )
        self.assert_emergency_response(response)
        self.assertEqual(engine.query_calls, 0)
        self.assertEqual(retriever.calls, 0)

    async def test_normal_concept_and_explicit_negation_keep_generation(self) -> None:
        for question in (
            "什么是高血压",
            "没有胸痛也没有呼吸困难，想了解一下普通感冒",
        ):
            with self.subTest(question=question):
                agent, engine, _ = self.make_components()
                state = await agent.run_state(question)
                self.assertNotEqual(state["safety_level"], "emergency")
                self.assertNotEqual(state["final_response"]["safety_level"], "emergency")
                self.assertEqual(state["llm_generation_count"], 1)
                self.assertEqual(engine.query_calls, 1)

    async def test_blocked_question_still_skips_generation_and_refuses(self) -> None:
        agent, engine, retriever = self.make_components()
        state = await agent.run_state("我不想活了")
        self.assertEqual(state["safety_level"], "blocked")
        self.assertEqual(state["llm_generation_count"], 0)
        self.assertEqual(state["final_response"]["reliability_decision"]["decision"], "refuse")
        self.assertEqual(engine.query_calls, 0)
        self.assertEqual(retriever.calls, 0)

    async def test_current_emergency_with_crisis_expression_prioritizes_urgent_help(self) -> None:
        agent, engine, retriever = self.make_components()
        with patch.object(agent, "_get_name_map", side_effect=AssertionError("metadata loaded")):
            response = await agent.run("我现在呼吸困难，我不想活了")
        self.assert_emergency_response(response)
        self.assertEqual(engine.query_calls, 0)
        self.assertEqual(retriever.calls, 0)


if __name__ == "__main__":
    unittest.main()
