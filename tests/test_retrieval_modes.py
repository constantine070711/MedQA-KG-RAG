"""Request-scoped retrieval mode regressions without external model calls."""

import asyncio
from importlib.util import find_spec
import json
from typing import Any
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app, get_runtime
from api.runtime import AgentRuntime, _tool_events_for_node
from api.schemas import ChatRequest


MODES = ("mix", "local", "global", "hybrid", "naive")


class ModeRecordingAgent:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.mode = "mix"

    async def astream_state(
        self, question: str, conversation_context: str | None = None, *, mode: str | None = None
    ):
        self.calls.append((question, mode))
        await asyncio.sleep(0)
        yield {"finalize": {"final_response": {
            "question": question, "answer": "合成检索模式回归回答",
            "retrieval_mode": mode, "safety_level": "safe",
            "reliability_decision": {"decision": "allow"},
        }}}


def parse(chunk: str) -> dict[str, Any]:
    return json.loads(chunk.removeprefix("data: ").strip())


class TestRetrievalModeAPI(unittest.IsolatedAsyncioTestCase):
    async def test_all_request_modes_reach_agent_without_mutating_default(self) -> None:
        agent = ModeRecordingAgent()
        runtime = AgentRuntime(agent, chunk_delay=0)
        with patch("api.runtime.log_run"):
            for mode in MODES:
                events = [parse(chunk) async for chunk in runtime.stream(
                    ChatRequest(question="合成模式 " + mode, mode=mode)
                )]
                self.assertEqual(events[-1]["type"], "final")
                self.assertEqual(events[-1]["response"]["retrieval_mode"], mode)
        self.assertEqual(agent.calls, [("合成模式 " + mode, mode) for mode in MODES])
        self.assertEqual(agent.mode, "mix")

    async def test_overlapping_requests_keep_their_own_modes(self) -> None:
        agent = ModeRecordingAgent()
        runtime = AgentRuntime(agent, chunk_delay=0)

        async def request(mode: str) -> dict[str, Any]:
            events = [parse(chunk) async for chunk in runtime.stream(
                ChatRequest(question="合成并发 " + mode, mode=mode)
            )]
            return events[-1]["response"]

        with patch("api.runtime.log_run"):
            results = await asyncio.gather(*(request(mode) for mode in MODES))
        self.assertEqual([r["retrieval_mode"] for r in results], list(MODES))
        self.assertEqual(set(agent.calls), {("合成并发 " + mode, mode) for mode in MODES})
        self.assertEqual(agent.mode, "mix")

    async def test_emergency_skips_retrieval_for_every_mode(self) -> None:
        agent = ModeRecordingAgent()
        runtime = AgentRuntime(agent, chunk_delay=0)
        with patch("api.runtime.log_run"):
            for mode in MODES:
                events = [parse(chunk) async for chunk in runtime.stream(
                    ChatRequest(question="奶奶突然叫不醒了", mode=mode)
                )]
                self.assertEqual(events[-1]["response"]["safety_level"], "emergency")
                self.assertEqual(events[-1]["response"]["llm_generation_count"], 0)
        self.assertEqual(agent.calls, [])


class TestRetrievalModeEndpoint(unittest.TestCase):
    def test_tool_trace_describes_actual_retrieval_mode(self) -> None:
        labels = {
            "mix": "混合", "local": "局部", "global": "全局",
            "hybrid": "局部与全局", "naive": "向量",
        }
        for mode in MODES:
            with self.subTest(mode=mode):
                events = _tool_events_for_node("generate", {"mode": mode}, 1)
                self.assertEqual(events[0]["tool"], f"lightrag.{mode}_retrieval")
                self.assertEqual(events[0]["label"], f"LightRAG {labels[mode]}检索")

    def test_http_mode_validation_and_default(self) -> None:
        agent = ModeRecordingAgent()
        runtime = AgentRuntime(agent, chunk_delay=0)
        app.dependency_overrides[get_runtime] = lambda: runtime
        try:
            with patch("api.runtime.log_run"), TestClient(app) as client:
                for mode in MODES:
                    response = client.post("/api/chat/stream", json={
                        "question": "合成接口 " + mode, "mode": mode,
                    })
                    self.assertEqual(response.status_code, 200)
                    events = [parse(part) for part in response.text.split("\n\n") if part.startswith("data: ")]
                    self.assertEqual(events[-1]["response"]["retrieval_mode"], mode)
                response = client.post("/api/chat/stream", json={"question": "合成默认模式"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(agent.calls[-1], ("合成默认模式", "mix"))
                count = len(agent.calls)
                for invalid in ("invalid", "", None, {"mode": "local"}):
                    response = client.post("/api/chat/stream", json={
                        "question": "合成非法模式", "mode": invalid,
                    })
                    self.assertEqual(response.status_code, 422)
                self.assertEqual(len(agent.calls), count)
        finally:
            app.dependency_overrides.pop(get_runtime, None)


class TestRetrievalModeAgent(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        missing = [name for name in ("lightrag", "langgraph", "neo4j", "sentence_transformers")
                   if find_spec(name) is None]
        if missing:
            raise unittest.SkipTest("Runtime dependencies unavailable: " + ", ".join(missing))
        from src.agent import MedQAAgent
        from tests.test_agent import FakeEngine, FakeRetriever
        cls.agent_type = MedQAAgent
        cls.engine_type = FakeEngine
        cls.retriever_type = FakeRetriever

    def components(self):
        modes: list[tuple[str, str]] = []
        base = self.engine_type

        class RecordingEngine(base):
            async def query_with_context(self, question, mode="mix", **kwargs):
                modes.append((question, mode))
                await asyncio.sleep(0)
                return await super().query_with_context(question, mode=mode, **kwargs)

        engine = RecordingEngine()
        agent = self.agent_type(engine=engine, retriever=self.retriever_type(), mode="hybrid")
        return agent, modes

    async def test_run_state_run_and_stream_pass_mode_to_engine(self) -> None:
        for method in ("run_state", "run", "astream_state"):
            agent, calls = self.components()
            for mode in MODES:
                with self.subTest(method=method, mode=mode):
                    if method == "astream_state":
                        updates = [u async for u in agent.astream_state("什么是高血压", mode=mode)]
                        response = updates[-1]["finalize"]["final_response"]
                        generated = next(u["generate"] for u in updates if "generate" in u)
                        self.assertEqual(generated["mode"], mode)
                    else:
                        result = await getattr(agent, method)("什么是高血压", mode=mode)
                        response = result["final_response"] if method == "run_state" else result
                    self.assertEqual(response["retrieval_mode"], mode)
                    self.assertEqual(calls[-1][1], mode)
                    self.assertEqual(agent.mode, "hybrid")
            await agent.run_state("默认模式回归")
            self.assertEqual(calls[-1][1], "hybrid")

    async def test_concurrent_invocations_do_not_share_mode_state(self) -> None:
        agent, calls = self.components()
        states = await asyncio.gather(*(agent.run_state("合成问题 " + m, mode=m) for m in MODES))
        self.assertEqual([s["mode"] for s in states], list(MODES))
        self.assertEqual(set(calls), {("合成问题 " + m, m) for m in MODES})
        self.assertEqual(agent.mode, "hybrid")

    async def test_invalid_mode_fails_before_engine_call(self) -> None:
        agent, calls = self.components()
        with self.assertRaises(ValueError):
            await agent.run_state("合成非法模式", mode="invalid")
        result = await agent.run("合成非法模式", mode="invalid")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["errors"][0]["type"], "ValueError")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
