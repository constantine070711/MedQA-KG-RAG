"""Real finalize/graph/SSE contracts with synthetic engines and retrieval."""

import asyncio
import hashlib
import importlib.util
import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app, get_runtime
from api.runtime import AgentRuntime
from api.schemas import ChatRequest, HistoryTurn
from src.answer_evidence import build_answer_evidence
from src.medical_core.emergency import assess_emergency, build_emergency_response


class TestAnswerEvidenceEmergency(unittest.IsolatedAsyncioTestCase):
    async def test_emergency_envelope_and_api_bypass_share_empty_claim_contract(
        self,
    ) -> None:
        question = "合成急症回归，突然胸痛喘不过气"
        response = build_emergency_response(question, assess_emergency(question))
        bundle = response["answer_evidence"]
        self.assertEqual(bundle["status"], "not_applicable")
        self.assertEqual(bundle["retrieval_state"], "not_run")
        self.assertEqual(bundle["claims"], [])
        self.assertEqual(
            bundle["answer_sha256"],
            hashlib.sha256(response["answer"].encode()).hexdigest(),
        )
        with (
            patch(
                "api.runtime._create_agent", side_effect=AssertionError("no model init")
            ),
            patch("api.runtime.log_run"),
        ):
            runtime = AgentRuntime(chunk_delay=0)
            events = [
                json.loads(chunk[6:])
                async for chunk in runtime.stream(ChatRequest(question=question))
            ]
        self.assertEqual(events[-1]["response"]["answer_evidence"], bundle)


class TestAnswerEvidenceAPI(unittest.TestCase):
    def test_http_sse_preserves_nested_claims_sources_and_unknown_fields(self) -> None:
        answer = "合成结论。[来源: docs/http.md]"
        bundle = build_answer_evidence(
            answer=answer,
            fused_context={
                "evidence": [
                    {
                        "id": "chunk::http",
                        "kind": "lightrag_chunk",
                        "payload": {
                            "chunk_id": "http",
                            "content": "合成接口原文。",
                            "file_path": "docs/http.md",
                        },
                    }
                ]
            },
        )

        class SyntheticAgent:
            async def astream_state(
                self, question, conversation_context=None, *, mode="mix"
            ):
                yield {
                    "finalize": {
                        "final_response": {
                            "question": question,
                            "answer": answer,
                            "answer_evidence": bundle,
                            "safety_level": "safe",
                            "errors": [],
                        }
                    }
                }

        previous = app.dependency_overrides.copy()
        app.dependency_overrides[get_runtime] = lambda: AgentRuntime(
            SyntheticAgent(), chunk_delay=0
        )
        try:
            with patch("api.runtime.log_run"), TestClient(app) as client:
                response = client.post(
                    "/api/chat/stream", json={"question": "合成接口结构回归"}
                )
            self.assertEqual(response.status_code, 200)
            events = [
                json.loads(line[6:])
                for line in response.text.splitlines()
                if line.startswith("data: ")
            ]
            self.assertEqual(events[-1]["response"]["answer_evidence"], bundle)
            self.assertIsNone(bundle["sources"][0]["metadata"]["institution"])
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous)


class TestAnswerEvidenceAgent(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        missing = [
            name
            for name in ("lightrag", "langgraph", "neo4j", "sentence_transformers")
            if importlib.util.find_spec(name) is None
        ]
        if missing:
            raise unittest.SkipTest(
                "Runtime dependencies unavailable: " + ", ".join(missing)
            )
        from src.agent import MedQAAgent
        from tests.test_agent import FakeEngine, FakeRetriever

        cls.agent_type = MedQAAgent
        cls.engine_type = FakeEngine
        cls.retriever_type = FakeRetriever

    def agent(self, answer: str = "合成结论。[来源: docs/synthetic.md]"):
        engine = self.engine_type(
            llm_response=answer,
            lr_data={
                "entities": [],
                "relationships": [],
                "chunks": [
                    {
                        "chunk_id": "synthetic",
                        "content": "合成资料。",
                        "file_path": "docs/synthetic.md",
                    }
                ],
            },
        )
        return self.agent_type(
            engine=engine, retriever=self.retriever_type(mode="empty"), name_map={}
        ), engine

    async def test_final_visible_answer_not_raw_generation_is_bound(self) -> None:
        agent, engine = self.agent("原始内容不得成为最终拒答的结论。")
        for decision in (
            {"decision": "refuse", "reason_code": "OUT_OF_KB"},
            {"decision": "revise", "reason_code": "UNSAFE_ANSWER_REPLACEMENT"},
        ):
            result = await agent._finalize(
                {
                    "question": "合成问题",
                    "llm_response": engine._llm_response,
                    "safety_level": "safe",
                    "reliability_decision": decision,
                }
            )
            response = result["final_response"]
            self.assertNotIn("原始内容", response["answer"])
            self.assertEqual(response["answer_evidence"]["claims"], [])
            self.assertEqual(
                response["answer_evidence"]["answer_sha256"],
                hashlib.sha256(response["answer"].encode()).hexdigest(),
            )

    async def test_finalized_answer_with_disclaimer_preserves_exact_offsets(
        self,
    ) -> None:
        agent, _ = self.agent()
        result = await agent._finalize(
            {
                "question": "合成问题",
                "llm_response": "🧪合成结论。",
                "safety_level": "safe",
                "reliability_decision": {
                    "decision": "revise",
                    "reason_code": "PERSONAL_SYMPTOM_REVISE",
                },
            }
        )
        response = result["final_response"]
        self.assertIn("医疗免责声明", response["answer"])
        self.assertEqual(
            [c["text"] for c in response["answer_evidence"]["claims"]], ["🧪合成结论。"]
        )

    async def test_final_response_restores_only_exact_local_document_provenance(
        self,
    ) -> None:
        from pathlib import Path

        from src.source_catalog import catalog_response

        row = catalog_response()["sources"][0]
        content = (Path(__file__).resolve().parents[1] / row["id"]).read_text(
            encoding="utf-8"
        )
        agent, _ = self.agent()
        result = await agent._finalize(
            {
                "question": "合成来源检查",
                "llm_response": "合成结论。",
                "safety_level": "safe",
                "reliability_decision": {"decision": "allow"},
                "lightrag_evidence": {
                    "chunks": [
                        {
                            "chunk_id": "exact",
                            "content": content.strip(),
                            "file_path": "unknown_source",
                        }
                    ]
                },
            }
        )
        source = result["final_response"]["answer_evidence"]["sources"][0]
        self.assertEqual(source["source_file"], row["id"])
        self.assertEqual(
            source["metadata"]["provenance_method"], "exact_full_document_sha256"
        )
        self.assertIsNone(source["metadata"]["institution"])

    async def test_graph_entrypoints_share_contract_without_extra_generation(
        self,
    ) -> None:
        for method in ("run_state", "run", "astream_state"):
            agent, engine = self.agent()
            if method == "astream_state":
                updates = [u async for u in agent.astream_state("合成结构说明")]
                response = updates[-1]["finalize"]["final_response"]
            else:
                result = await getattr(agent, method)("合成结构说明")
                response = result["final_response"] if method == "run_state" else result
            bundle = response["answer_evidence"]
            self.assertEqual(bundle["status"], "ready")
            self.assertEqual(
                bundle["claims"][0]["evidence_links"][0]["source_id"], "S1"
            )
            self.assertEqual(
                bundle["claims"][0]["verification"]["status"], "unverified"
            )
            self.assertEqual(engine.query_calls, 1)

    async def test_real_agent_sse_keeps_structure_and_does_not_source_history(
        self,
    ) -> None:
        agent, engine = self.agent()
        history = [HistoryTurn(question="旧合成问题", answer="旧资料标记。")]
        with patch("api.runtime.log_run"):
            runtime = AgentRuntime(agent, chunk_delay=0)
            events = [
                json.loads(chunk[6:])
                async for chunk in runtime.stream(
                    ChatRequest(question="合成结构说明", history=history)
                )
            ]
        self.assertEqual(events[-1]["type"], "final")
        response = events[-1]["response"]
        self.assertEqual(
            "".join(event.get("delta", "") for event in events), response["answer"]
        )
        self.assertNotIn(
            "旧资料标记", json.dumps(response["answer_evidence"], ensure_ascii=False)
        )
        self.assertIn("旧资料标记", engine.last_system_prompt)

    async def test_concurrent_turns_do_not_share_claims_or_sources(self) -> None:
        from tests.test_agent import FakeEngine

        class PerTurnEngine(FakeEngine):
            async def query_with_context(self, question, **kwargs):
                await asyncio.sleep(0)
                return {
                    "llm_response": question + "。[来源: " + question + ".md]",
                    "data": {
                        "chunks": [
                            {
                                "chunk_id": question,
                                "content": question + "资料",
                                "file_path": question + ".md",
                            }
                        ]
                    },
                }

        agent = self.agent_type(
            engine=PerTurnEngine(),
            retriever=self.retriever_type(mode="empty"),
            name_map={},
        )
        responses = await asyncio.gather(*(agent.run(q) for q in ("合成甲", "合成乙")))
        for q, response in zip(("合成甲", "合成乙"), responses):
            self.assertEqual(
                response["answer_evidence"]["sources"][0]["source_file"], q + ".md"
            )
            self.assertEqual(
                response["answer_evidence"]["claims"][0]["text"],
                q + "。[来源: " + q + ".md]",
            )

    async def test_opt_in_review_survives_real_graph_and_sse(self) -> None:
        from tests.test_claim_verification import Reviewer

        agent, engine = self.agent()
        reviewer = Reviewer("insufficient")
        agent._claim_reviewer = reviewer
        with patch("api.runtime.log_run"):
            runtime = AgentRuntime(agent, chunk_delay=0)
            events = [
                json.loads(chunk[6:])
                async for chunk in runtime.stream(ChatRequest(question="合成结构说明"))
            ]
        response = events[-1]["response"]
        self.assertEqual(
            response["answer_evidence"]["claims"][0]["verification"]["status"],
            "insufficient",
        )
        self.assertEqual(
            response["answer_evidence"]["verification_run"]["model_calls"], 1
        )
        self.assertEqual(response["llm_generation_count"], 1)
        self.assertEqual(engine.query_calls, 1)
        self.assertEqual(len(reviewer.calls), 1)

    async def test_review_failure_does_not_change_visible_answer_or_decision(
        self,
    ) -> None:
        class FailedReviewer:
            async def review(self, pairs):
                raise RuntimeError("synthetic failure")

        agent, _ = self.agent()
        baseline = await agent.run("合成结构说明")
        agent._claim_reviewer = FailedReviewer()
        failed = await agent.run("合成结构说明")
        self.assertEqual(failed["answer"], baseline["answer"])
        self.assertEqual(
            failed["reliability_decision"], baseline["reliability_decision"]
        )
        self.assertEqual(
            failed["answer_evidence"]["verification_run"]["state"], "error"
        )

    async def test_emergency_and_blocked_never_call_opt_in_reviewer(self) -> None:
        from tests.test_claim_verification import Reviewer

        agent, engine = self.agent()
        reviewer = Reviewer()
        agent._claim_reviewer = reviewer
        for question in ("突然胸痛喘不过气", "我不想活了"):
            result = await agent.run(question)
            self.assertEqual(result["answer_evidence"]["status"], "not_applicable")
        self.assertEqual(reviewer.calls, [])
        self.assertEqual(engine.query_calls, 0)


if __name__ == "__main__":
    unittest.main()
