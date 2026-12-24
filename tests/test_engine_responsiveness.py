"""Cold loading cancellation must not block or duplicate the shared engine."""
import asyncio
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from api.runtime import AgentRuntime
from api.schemas import ChatRequest


class TestColdEngine(unittest.IsolatedAsyncioTestCase):
    def test_latin_device_name_next_to_chinese_is_general(self):
        from src.question_domain import classify_domain
        self.assertEqual(classify_domain("WiFi的2.4G和5G有什么区别？", safety_level="safe", medical=False, family=False), "general")

    async def test_emergency_and_cancellation_during_first_load(self):
        from src.agent import MedQAAgent

        entered, release = threading.Event(), threading.Event()

        class Engine:
            async def initialize(self):
                pass

        def factory():
            entered.set()
            release.wait(3)
            return Engine()

        agent = MedQAAgent()
        with patch("src.agent._new_engine", side_effect=factory) as build:
            first = asyncio.create_task(agent._get_engine())
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                emergency = AgentRuntime(agent=SimpleNamespace())
                events = [chunk async for chunk in emergency.stream(ChatRequest(question="爸爸突然胸痛，喘不过气了"))]
                self.assertTrue(any('EMERGENCY_ESCALATION' in e for e in events))
                first.cancel()
                await asyncio.gather(first, return_exceptions=True)
                second = asyncio.create_task(agent._get_engine())
                await asyncio.sleep(0.01)
                self.assertFalse(second.done())
                release.set()
                self.assertIsInstance(await second, Engine)
                self.assertEqual(build.call_count, 1)
            finally:
                release.set()
                await asyncio.gather(first, return_exceptions=True)

    async def test_embedding_worker_preserves_event_loop(self):
        from src.embedder import Embedder

        embedder = Embedder()
        import copy
        self.assertIs(copy.deepcopy(embedder), embedder)
        entered, release = threading.Event(), threading.Event()

        def encode(*args, **kwargs):
            entered.set()
            release.wait(3)
            return "encoded"

        embedder._model = SimpleNamespace(encode=encode)
        task = asyncio.create_task(embedder.embedding_func(["synthetic"]))
        try:
            self.assertTrue(await asyncio.to_thread(entered.wait, 1))
            await asyncio.sleep(0.01)
            self.assertFalse(task.done())
        finally:
            release.set()
        self.assertEqual(await task, "encoded")
