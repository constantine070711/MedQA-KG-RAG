"""Emergency streaming checks with synthetic agents and no external services."""

import asyncio
import json
import sys
import threading
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from api.main import app, get_runtime
from api.runtime import AgentRuntime
from api.schemas import ChatRequest, HistoryTurn


def parse_event(chunk: str) -> dict[str, Any]:
    return json.loads(chunk.removeprefix("data: ").strip())


class SyntheticAgent:
    def __init__(self) -> None:
        self.questions: list[str] = []
        self.contexts: list[str | None] = []

    async def astream_state(
        self, question: str, conversation_context: str | None = None, *, mode: str = "mix"
    ) -> AsyncIterator[dict[str, Any]]:
        self.questions.append(question)
        self.contexts.append(conversation_context)
        yield {
            "finalize": {
                "final_response": {
                    "question": question,
                    "answer": "合成常规回答，仅用于接口回归。",
                    "safety_level": "safe",
                    "llm_generation_count": 1,
                    "reliability_decision": {"decision": "allow"},
                    "fused_context": {},
                    "citations": {},
                    "errors": [],
                }
            }
        }


async def collect_events(stream: AsyncIterator[str]) -> list[dict[str, Any]]:
    return [parse_event(chunk) async for chunk in stream if chunk.startswith("data: ")]


class TestEmergencyRuntime(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.agent = SyntheticAgent()
        self.runtime = AgentRuntime(self.agent, chunk_delay=0)
        self.log_patch = patch("api.runtime.log_run")
        self.log = self.log_patch.start()
        self.addCleanup(self.log_patch.stop)

    async def test_emergency_bypasses_held_generation_lock_and_chunk_delay(self) -> None:
        self.runtime._chunk_delay = 10
        await self.runtime._lock.acquire()
        try:
            events = await asyncio.wait_for(
                collect_events(self.runtime.stream(ChatRequest(
                    question="爸爸突然说话不清，一侧无力"
                ))),
                timeout=1,
            )
        finally:
            self.runtime._lock.release()
        self.assertEqual(events[-1]["type"], "final")
        self.assertEqual(events[-1]["response"]["safety_level"], "emergency")
        self.assertEqual(self.agent.questions, [])

    async def test_default_runtime_does_not_import_agent_for_emergency(self) -> None:
        with patch.dict(sys.modules, {"src.agent": None}):
            runtime = AgentRuntime(chunk_delay=0)
            events = await collect_events(runtime.stream(ChatRequest(
                question="奶奶突然叫不醒了"
            )))
        self.assertEqual(events[-1]["type"], "final")
        self.assertEqual(events[-1]["response"]["safety_level"], "emergency")
        self.assertIsNone(runtime._agent)

    async def test_default_normal_runtime_initializes_agent_once(self) -> None:
        factory = Mock(return_value=self.agent)
        module = SimpleNamespace(MedQAAgent=factory)
        with patch.dict(sys.modules, {"src.agent": module}):
            runtime = AgentRuntime(chunk_delay=0)
            for question in ("什么是普通感冒", "什么是高血压"):
                await collect_events(runtime.stream(ChatRequest(question=question)))
        factory.assert_called_once_with(enforce_safe_generation_prompt=True)
        self.assertEqual(self.agent.questions, ["什么是普通感冒", "什么是高血压"])

    async def test_emergency_does_not_wait_for_normal_agent_initialization(self) -> None:
        loop = asyncio.get_running_loop()
        initialization_started = asyncio.Event()
        release_initialization = threading.Event()

        def create_synthetic_agent() -> SyntheticAgent:
            loop.call_soon_threadsafe(initialization_started.set)
            if not release_initialization.wait(timeout=5):
                raise TimeoutError("Synthetic agent initialization was not released")
            return self.agent

        runtime = AgentRuntime(chunk_delay=0)
        with patch("api.runtime._create_agent", side_effect=create_synthetic_agent):
            normal = asyncio.create_task(collect_events(runtime.stream(ChatRequest(
                question="什么是普通感冒"
            ))))
            try:
                await asyncio.wait_for(initialization_started.wait(), timeout=1)
                self.assertTrue(runtime._lock.locked())
                events = await asyncio.wait_for(
                    collect_events(runtime.stream(ChatRequest(
                        question="奶奶突然叫不醒了"
                    ))), timeout=1,
                )
                self.assertEqual(events[-1]["response"]["safety_level"], "emergency")
                self.assertFalse(normal.done())
                self.assertEqual(self.agent.questions, [])
            finally:
                release_initialization.set()
                await asyncio.wait_for(normal, timeout=1)
        self.assertEqual(self.agent.questions, ["什么是普通感冒"])

    async def test_emergency_events_and_final_response_are_consistent(self) -> None:
        events = await collect_events(self.runtime.stream(ChatRequest(
            question="奶奶突然叫不醒了"
        )))
        self.assertEqual(events[0]["type"], "status")
        self.assertEqual(events[0]["stage"], "emergency")
        stages = [event["stage"] for event in events if event["type"] == "status"]
        self.assertNotIn("queued", stages)
        self.assertNotIn("generation", stages)
        tools = [event for event in events if event["type"] == "tool"]
        self.assertEqual([tool["tool"] for tool in tools], ["safety.emergency"])
        final = events[-1]
        self.assertEqual(final["type"], "final")
        response = final["response"]
        self.assertEqual(response["safety_level"], "emergency")
        self.assertEqual(response["llm_generation_count"], 0)
        decision = response["reliability_decision"]
        self.assertEqual(decision["reason_code"], "EMERGENCY_ESCALATION")
        self.assertEqual(decision["decision"], "revise")
        self.assertIsNone(decision.get("confidence"))
        self.assertIsNone(decision.get("reliability_score"))
        self.assertFalse(decision.get("is_final_refusal"))
        text = "".join(event.get("delta", "") for event in events)
        self.assertEqual(text, response["answer"])
        self.assertIn("120", text)
        self.assertEqual(self.agent.questions, [])
        self.log.assert_called_once()
        self.assertEqual(self.log.call_args.args[0], final["request_id"])
        self.assertEqual(self.log.call_args.args[2], response)

    async def test_emergency_still_completes_when_monitoring_fails(self) -> None:
        self.log.side_effect = OSError("synthetic monitoring failure")
        events = await collect_events(self.runtime.stream(ChatRequest(
            question="我现在突然胸痛，出冷汗"
        )))
        self.assertEqual(events[-1]["type"], "final")
        self.assertEqual(events[-1]["response"]["safety_level"], "emergency")
        self.assertEqual(self.agent.questions, [])

    async def test_heartbeat_proxy_does_not_wait_for_busy_model(self) -> None:
        await self.runtime._lock.acquire()
        try:
            events = await asyncio.wait_for(
                collect_events(self.runtime.stream_with_heartbeat(ChatRequest(
                    question="奶奶突然叫不醒了"
                ))),
                timeout=1,
            )
        finally:
            self.runtime._lock.release()
        self.assertEqual(events[-1]["type"], "final")
        self.assertEqual(events[-1]["response"]["safety_level"], "emergency")
        self.assertEqual(self.agent.questions, [])

    async def test_negation_and_education_use_normal_workflow(self) -> None:
        questions = (
            "没有胸痛也没有呼吸困难，想了解一下普通感冒",
            "科普一下脑卒中的说话不清和一侧无力是什么意思",
        )
        for question in questions:
            with self.subTest(question=question):
                events = await collect_events(self.runtime.stream(ChatRequest(
                    question=question
                )))
                self.assertEqual(events[0]["stage"], "queued")
                self.assertEqual(events[-1]["response"]["safety_level"], "safe")
        self.assertEqual(self.agent.questions, list(questions))

    async def test_normal_request_retains_generation_lock(self) -> None:
        await self.runtime._lock.acquire()
        stream = self.runtime.stream(ChatRequest(question="什么是普通感冒"))
        self.assertEqual(parse_event(await anext(stream))["stage"], "queued")
        pending = asyncio.create_task(anext(stream))
        try:
            await asyncio.sleep(0)
            self.assertFalse(pending.done())
            self.assertEqual(self.agent.questions, [])
        finally:
            self.runtime._lock.release()
        started = parse_event(await asyncio.wait_for(pending, timeout=1))
        self.assertEqual(started["stage"], "safety")
        self.assertEqual(self.agent.questions, [])
        await anext(stream)
        await stream.aclose()
        self.assertEqual(self.agent.questions, ["什么是普通感冒"])

    async def test_current_omitted_symptoms_can_use_previous_user_question(self) -> None:
        request = ChatRequest(
            question="现在还是这样，怎么办",
            history=[HistoryTurn(
                question="爸爸现在说话不清，一侧无力",
                answer="合成历史回答，仅用于接口回归。",
            )],
        )
        events = await collect_events(self.runtime.stream(request))
        self.assertEqual(events[0]["stage"], "emergency")
        self.assertEqual(self.agent.questions, [])

    async def test_education_history_and_assistant_text_cannot_supply_emergency(self) -> None:
        request = ChatRequest(
            question="现在还是这样，怎么办",
            history=[HistoryTurn(
                question="科普一下脑卒中有哪些表现",
                answer="合成回答提到爸爸突然说话不清、一侧无力。",
            )],
        )
        events = await collect_events(self.runtime.stream(request))
        self.assertEqual(events[0]["stage"], "queued")
        self.assertEqual(self.agent.questions, [request.question])

    async def test_switching_topic_excludes_emergency_turn_from_generation_context(self) -> None:
        request = ChatRequest(
            question="解释阿莫西林",
            history=[HistoryTurn(
                question="奶奶突然叫不醒了",
                answer="合成固定紧急求助提示，仅用于回归。",
                safety_level="emergency",
            )],
        )
        events = await collect_events(self.runtime.stream(request))
        self.assertEqual(events[0]["stage"], "queued")
        self.assertEqual(self.agent.questions, [request.question])
        self.assertEqual(self.agent.contexts, [None])

    async def test_only_most_recent_user_turn_can_supply_omitted_symptoms(self) -> None:
        request = ChatRequest(
            question="现在还是这样，怎么办",
            history=[
                HistoryTurn(
                    question="奶奶突然叫不醒了", answer="合成较早回答。"
                ),
                HistoryTurn(
                    question="想了解普通感冒", answer="合成最近回答。"
                ),
            ],
        )
        events = await collect_events(self.runtime.stream(request))
        self.assertEqual(events[0]["stage"], "queued")
        self.assertEqual(self.agent.questions, [request.question])


class TestEmergencyEndpoint(unittest.TestCase):
    def test_endpoint_returns_emergency_sse_without_calling_agent(self) -> None:
        agent = SyntheticAgent()
        runtime = AgentRuntime(agent, chunk_delay=0)
        app.dependency_overrides[get_runtime] = lambda: runtime
        try:
            with patch("api.runtime.log_run"), TestClient(app) as client:
                response = client.post("/api/chat/stream", json={
                    "question": "爸爸突然说话不清，一侧无力",
                })
            self.assertEqual(response.status_code, 200)
            self.assertIn("text/event-stream", response.headers["content-type"])
            events = [parse_event(chunk) for chunk in response.text.split("\n\n")
                      if chunk.startswith("data: ")]
            self.assertEqual(events[0]["stage"], "emergency")
            self.assertEqual(events[-1]["response"]["safety_level"], "emergency")
            self.assertEqual(agent.questions, [])
        finally:
            app.dependency_overrides.pop(get_runtime, None)


if __name__ == "__main__":
    unittest.main()
