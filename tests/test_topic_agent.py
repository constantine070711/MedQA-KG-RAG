"""Actual Agent topic propagation with dependency-only fakes."""

import unittest

from src.agent import MedQAAgent
from src.knowledge_topics import topic_chunks
from tests.test_agent import FakeEngine, FakeRetriever


class TestTopicAgent(unittest.IsolatedAsyncioTestCase):
    async def test_empty_legacy_index_uses_attributed_topics_once(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import AsyncMock

        from src.rag_engine import RAGEngine

        rag = SimpleNamespace(
            aquery_llm=AsyncMock(
                return_value={
                    "status": "failure",
                    "data": {},
                    "metadata": {"failure_reason": "no_results"},
                    "llm_response": {"content": "No results"},
                }
            ),
            llm_model_func=AsyncMock(
                return_value="高血压可能没有症状。[来源: topic/HTN-01.md]"
            ),
            llm_response_cache=SimpleNamespace(
                global_config={"enable_llm_cache": True}
            ),
        )
        engine = RAGEngine.__new__(RAGEngine)
        engine._rag = rag
        agent = MedQAAgent(
            engine=engine, retriever=FakeRetriever(mode="empty"), name_map={}
        )
        response = await agent.run("高血压有哪些症状")
        rag.aquery_llm.assert_awaited_once()
        rag.llm_model_func.assert_awaited_once()
        self.assertIn(
            topic_chunks("高血压")[0]["content"],
            rag.llm_model_func.call_args.kwargs["system_prompt"],
        )
        self.assertIn("高血压可能没有症状", response["answer"])
        self.assertEqual(len(response["answer_evidence"]["sources"]), 3)

    async def test_prompt_and_final_sources_share_exact_topic_excerpts(self) -> None:
        engine = FakeEngine(
            llm_response="高血压通常没有明显症状。[来源: topic/HTN-01.md]", lr_data={}
        )
        agent = MedQAAgent(
            engine=engine, retriever=FakeRetriever(mode="empty"), name_map={}
        )
        response = await agent.run("高血压有没有症状")
        sources = response["answer_evidence"]["sources"]
        for chunk in topic_chunks("高血压"):
            self.assertIn(chunk["content"], engine.last_system_prompt)
            source = next(s for s in sources if s["source_file"] == chunk["file_path"])
            self.assertEqual(source["excerpt"], chunk["content"])
            self.assertEqual(source["metadata"]["institution"], chunk["institution"])
        self.assertEqual(engine.query_calls, 1)

    async def test_next_question_and_emergency_do_not_reuse_topic_evidence(
        self,
    ) -> None:
        engine = FakeEngine(lr_data={})
        agent = MedQAAgent(
            engine=engine, retriever=FakeRetriever(mode="empty"), name_map={}
        )
        await agent.run("高血压是什么")
        response = await agent.run("普通感冒是什么")
        self.assertFalse(response["answer_evidence"]["sources"])
        self.assertNotIn("topic/HTN", engine.last_system_prompt or "")
        calls = engine.query_calls
        urgent = await agent.run("高血压患者突然叫不醒了")
        self.assertEqual(urgent["safety_level"], "emergency")
        self.assertEqual(engine.query_calls, calls)
        self.assertFalse(urgent["answer_evidence"]["sources"])
