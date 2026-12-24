"""Population coverage, disconnected work and first-request retry regressions."""

import asyncio
import threading
import unittest
from typing import Any
from unittest.mock import patch

from api.request_tasks import RequestDisconnected, run_request_task
from api.runtime import AgentRuntime
from src.health_claims import check_health_claims
from src.knowledge_topics import (
    topic_chunks,
    topic_prompt,
    topic_reading,
    topic_selection,
)


class TestPopulationCoverage(unittest.TestCase):
    def test_diabetes_types_are_not_silently_interchanged(self) -> None:
        for text in (
            "糖尿病",
            "1型糖尿病",
            "一型糖尿病",
            "妊娠糖尿病",
            "type 1 diabetes",
            "T1DM",
            "1型和2型糖尿病的区别",
            "比较1型糖尿病与2型糖尿病",
        ):
            self.assertEqual(topic_chunks(text), [], text)
            self.assertTrue(topic_selection(text)[1], text)
            self.assertTrue(topic_reading(text)["coverage_notes"], text)
        for text in (
            "2型糖尿病",
            "2 型糖尿病",
            "二型糖尿病",
            "type 2 diabetes",
            "II型糖尿病",
            "type II diabetes",
            "T2DM",
            "糖尿病2型",
        ):
            self.assertEqual(len(topic_chunks(text)), 3, text)
        self.assertIn("不会自动当作2型", topic_prompt("糖尿病")[0])

    def test_special_hypertension_does_not_reuse_general_population(self) -> None:
        for text in ("肺动脉高血压", "颅内高血压", "妊娠高血压"):
            self.assertEqual(topic_chunks(text), [], text)
        self.assertEqual(len(topic_chunks("高血压")), 3)
        self.assertEqual(topic_chunks("notahypertensionword"), [])


class TestOwnedRequestTasks(unittest.IsolatedAsyncioTestCase):
    async def test_processing_timeout_releases_queue_for_next_request(self) -> None:
        import json

        from api.schemas import ChatRequest

        cancelled = asyncio.Event()

        class SlowAgent:
            async def astream_state(self, *args: Any, **kwargs: Any) -> Any:
                try:
                    await asyncio.sleep(10)
                    yield {}
                finally:
                    cancelled.set()

        runtime = AgentRuntime(SlowAgent(), processing_timeout_seconds=0.02)
        for _ in range(2):
            events = [
                json.loads(c[6:])
                async for c in runtime.stream(ChatRequest(question="普通问题"))
            ]
            self.assertIn("处理等待过久", events[-1]["message"])
            self.assertFalse(runtime._lock.locked())
        self.assertTrue(cancelled.is_set())

    async def test_queue_timeout_does_not_leak_lock(self) -> None:
        import json

        from api.schemas import ChatRequest

        runtime = AgentRuntime(object(), queue_timeout_seconds=0.02)
        await runtime._lock.acquire()
        events = [
            json.loads(chunk[6:])
            async for chunk in runtime.stream(ChatRequest(question="普通问题"))
        ]
        self.assertEqual(events[-1]["type"], "error")
        self.assertIn("未开始处理", events[-1]["message"])
        runtime._lock.release()
        self.assertFalse(runtime._lock.locked())

    async def test_disconnect_and_timeout_cancel_provider_operation(self) -> None:
        for timeout, disconnected in ((0.02, False), (1.0, True)):
            cancelled = asyncio.Event()

            async def operation(cancelled: asyncio.Event = cancelled) -> str:
                try:
                    await asyncio.sleep(10)
                    return "unexpected"
                finally:
                    cancelled.set()

            async def check(disconnected: bool = disconnected) -> bool:
                return disconnected

            with self.assertRaises(
                RequestDisconnected if disconnected else TimeoutError
            ):
                await run_request_task(operation(), check, timeout_seconds=timeout)
            self.assertTrue(cancelled.is_set())

    async def test_success_and_parent_cancel_cleanup(self) -> None:
        async def connected() -> bool:
            return False

        self.assertEqual(
            await run_request_task(
                asyncio.sleep(0, result="ok"), connected, timeout_seconds=1
            ),
            "ok",
        )
        task = asyncio.create_task(
            run_request_task(asyncio.sleep(10), connected, timeout_seconds=20)
        )
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_cancelled_initial_waiter_does_not_create_two_initializers(
        self,
    ) -> None:
        entered, release = threading.Event(), threading.Event()
        instance = object()

        def create() -> object:
            entered.set()
            release.wait(2)
            return instance

        runtime = AgentRuntime()
        with patch("api.runtime._create_agent", side_effect=create) as factory:
            first = asyncio.create_task(runtime._ready_agent())
            await asyncio.to_thread(entered.wait, 1)
            first.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await first
            second = asyncio.create_task(runtime._ready_agent())
            release.set()
            self.assertIs(await second, instance)
            self.assertEqual(factory.call_count, 1)

    async def test_unspecified_diabetes_never_reaches_review_model(self) -> None:
        class Reviewer:
            async def review(self, pairs: list[Any]) -> object:
                raise AssertionError("no topic should reach the model")

        result = await check_health_claims(["糖尿病都一样"], reviewer=Reviewer())
        self.assertEqual(result["model_calls"], 0)
        self.assertTrue(result["items"][0]["coverage_notes"])


class TestEngineRetry(unittest.IsolatedAsyncioTestCase):
    async def test_sync_graph_read_does_not_block_other_requests(self) -> None:
        from src.agent import MedQAAgent

        entered, release = threading.Event(), threading.Event()

        def slow_read(*args: Any, **kwargs: Any) -> dict[str, Any]:
            entered.set()
            release.wait(2)
            return {}

        agent = MedQAAgent()
        with patch("src.agent._retrieve_neo4j", side_effect=slow_read):
            task = asyncio.create_task(agent._neo4j_retrieve({"question": "高血压"}))
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                await asyncio.sleep(0.01)
                self.assertFalse(task.done(), "graph driver blocked the event loop")
            finally:
                release.set()
                await task

    async def test_failed_engine_initialization_is_not_saved(self) -> None:
        from src.agent import MedQAAgent

        agent = MedQAAgent()

        class Broken:
            async def initialize(self) -> None:
                raise RuntimeError("synthetic first-start failure")

        with patch("src.agent._new_engine", return_value=Broken()) as factory:
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    await agent._get_engine()
            self.assertEqual(factory.call_count, 2)
            self.assertIsNone(agent._engine)
