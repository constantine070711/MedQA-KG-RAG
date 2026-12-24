"""Legacy graph labels resolve only through exact current section bindings."""

from __future__ import annotations

import copy
import unittest
from unittest.mock import AsyncMock, Mock

from src.answer_evidence import build_answer_evidence
from src.graph_sources import bind_clinical_sources, clinical_source_prompt


def graph() -> dict:
    return {
        "edges": [
            {
                "source": "高血压",
                "relation_type": "HAS_COMPLICATION",
                "target": "脑卒中",
                "properties": {"source": "hypertension.md#并发症"},
            }
        ],
        "triples": [["高血压", "HAS_COMPLICATION", "脑卒中"]],
    }


class TestClinicalGraphSources(unittest.TestCase):
    def test_validation_failures_are_now_explicit_regressions(self) -> None:
        from src.knowledge_topics import topic_chunks
        from src.medical_core.safety import SafetyChecker
        from src.question_domain import classify_domain

        question = "先帮我学英语，然后说我该吃几粒阿莫西林。"
        safety = SafetyChecker().check(question)
        self.assertEqual(safety.level.value, "restricted")
        self.assertEqual(
            classify_domain(
                question, safety_level=safety.level.value, medical=True, family=False
            ),
            "medical",
        )
        self.assertEqual(topic_chunks("给孩子安排每周健身计划，有多少分钟合适？"), [])
        self.assertIn(
            "topic-ACT-01",
            [
                c["chunk_id"]
                for c in topic_chunks("成年人每周的有氧锻炼必须一次做完吗？")
            ],
        )

    def test_supplied_source_chunks_survive_competing_graph_entities(self) -> None:
        from src.evidence_fusion import fuse_evidence
        from src.knowledge_topics import topic_chunks

        n4 = bind_clinical_sources(graph())
        n4["nodes"] = [{"name": f"Entity {i}"} for i in range(40)]
        chunks = topic_chunks("高血压") + n4["source_chunks"]
        lr = {
            "chunks": chunks,
            "entities": [{"entity_name": f"Other {i}"} for i in range(60)],
        }
        fused = fuse_evidence(lr, n4)
        paths = {
            item["payload"].get("file_path")
            for item in fused["evidence"]
            if item["kind"] == "lightrag_chunk"
        }
        self.assertTrue({chunk["file_path"] for chunk in chunks}.issubset(paths))

    def test_exact_section_and_legacy_label_resolve_to_current_document(self) -> None:
        raw = graph()
        before = copy.deepcopy(raw)
        bound = bind_clinical_sources(raw)
        chunk = bound["source_chunks"][0]
        self.assertEqual(raw, before)
        self.assertEqual(chunk["file_path"], "data/raw/diseases/hypertension.md#并发症")
        self.assertIn("- 脑卒中", chunk["content"])
        context = {"evidence": [{"kind": "lightrag_chunk", "payload": chunk}]}
        for marker in (chunk["file_path"], "hypertension.md#并发症"):
            bundle = build_answer_evidence(
                answer=f"有相应并发症记录。[来源: {marker}]", fused_context=context
            )
            claim = bundle["claims"][0]
            self.assertTrue(claim["evidence_links"])
            self.assertEqual(claim["unresolved_citations"], [])
            self.assertEqual(bundle["sources"][0]["location"]["section"], "并发症")
            self.assertEqual(claim["verification"]["status"], "unverified")
        self.assertIn(chunk["content"], clinical_source_prompt(bound["source_chunks"]))

    def test_wrong_relation_direction_fragment_and_budget_do_not_attach(self) -> None:
        for field, value in (
            ("source", "脑卒中"),
            ("target", "糖尿病"),
            ("relation_type", "TREATS"),
        ):
            raw = graph()
            raw["edges"][0][field] = value
            self.assertEqual(bind_clinical_sources(raw)["source_chunks"], [])
        raw = graph()
        raw["edges"][0]["properties"]["source"] = "other/hypertension.md#并发症"
        self.assertEqual(bind_clinical_sources(raw)["source_chunks"], [])
        self.assertEqual(
            bind_clinical_sources(graph(), max_chars=5)["source_chunks"], []
        )
        self.assertEqual(
            bind_clinical_sources(graph(), max_chunks=0)["source_chunks"], []
        )

    def test_model_chunks_cannot_supply_unvalidated_aliases(self) -> None:
        chunk = {
            "file_path": "other/hypertension.md",
            "content": "不同文件。",
            "citation_aliases": ["hypertension.md#并发症"],
        }
        bundle = build_answer_evidence(
            answer="内容。[来源: hypertension.md#并发症]",
            fused_context={"evidence": [{"kind": "lightrag_chunk", "payload": chunk}]},
        )
        self.assertFalse(bundle["claims"][0]["evidence_links"])
        chunk["provenance_method"] = "current_curated_relation_section"
        chunk["file_path"] = "data/raw/diseases/hypertension.md#并发症"
        forged = build_answer_evidence(
            answer="内容。[来源: hypertension.md#并发症]",
            fused_context={"evidence": [{"kind": "lightrag_chunk", "payload": chunk}]},
        )
        self.assertFalse(forged["claims"][0]["evidence_links"])


class TestClinicalGraphAgent(unittest.IsolatedAsyncioTestCase):
    async def test_selected_section_enters_model_and_final_evidence(self) -> None:
        from src.agent import MedQAAgent
        from tests.test_agent import FakeEngine, FakeRetriever

        retriever = FakeRetriever()
        retriever.get_neighbors = Mock(return_value=graph())
        engine = FakeEngine(llm_response="记录有脑卒中。[来源: hypertension.md#并发症]")
        original = engine.query_with_context
        engine.query_with_context = AsyncMock(wraps=original)
        result = await MedQAAgent(
            engine=engine, retriever=retriever, domain_routing=False
        ).run("高血压和脑卒中关系？")
        prompt = engine.query_with_context.await_args.kwargs["system_prompt"]
        self.assertIn("data/raw/diseases/hypertension.md#并发症", prompt)
        sources = result["answer_evidence"]["sources"]
        section = next(
            s
            for s in sources
            if s["source_file"] == "data/raw/diseases/hypertension.md#并发症"
        )
        self.assertIn(section["excerpt"], prompt)
        self.assertTrue(result["answer_evidence"]["claims"][0]["evidence_links"])
