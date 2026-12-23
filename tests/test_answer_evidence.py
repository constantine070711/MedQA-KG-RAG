"""Contract tests for candidate claims, exact provenance, and unverified links."""

import copy
import hashlib
import json
import unittest

from src.answer_evidence import build_answer_evidence


def context() -> dict:
    return {
        "status": "ok",
        "evidence": [
            {
                "id": "chunk::a",
                "kind": "lightrag_chunk",
                "sources": ["lightrag_vector"],
                "payload": {
                    "chunk_id": "a",
                    "content": "合成原文甲。",
                    "file_path": "docs/a.md",
                },
            },
            {
                "id": "triple::a",
                "kind": "neo4j_triple",
                "sources": ["neo4j_graph"],
                "payload": {
                    "source": "甲",
                    "target": "乙",
                    "relation_type": "RELATED_TO",
                },
            },
        ],
    }


class TestAnswerEvidence(unittest.TestCase):
    def build(self, answer: str = "合成结论甲。", **kwargs):
        kwargs.setdefault("fused_context", context())
        return build_answer_evidence(answer=answer, **kwargs)

    def test_candidate_spans_reproduce_final_answer_with_unicode(self):
        answer = "## 说明\n- 🧪 合成结论甲。[1] 合成结论乙！\n\n后续说明。"
        result = self.build(answer)
        self.assertEqual(result["offset_unit"], "unicode_code_point")
        self.assertEqual(
            [c["text"] for c in result["claims"]],
            ["🧪 合成结论甲。[1]", "合成结论乙！", "后续说明。"],
        )
        for claim in result["claims"]:
            self.assertEqual(answer[claim["start"] : claim["end"]], claim["text"])
        self.assertEqual(
            result["answer_sha256"], hashlib.sha256(answer.encode()).hexdigest()
        )

    def test_decimal_and_numbered_list_remain_intact(self):
        result = self.build("1. 合成数值 0.5，仅供结构测试。\n2) 另一个候选。")
        self.assertEqual(result["claims"][0]["text"], "合成数值 0.5，仅供结构测试。")
        self.assertEqual(result["claims"][1]["text"], "另一个候选。")
        english = self.build("Synthetic value 0.5. [1] Next sentence.")
        self.assertEqual(
            [c["text"] for c in english["claims"]],
            ["Synthetic value 0.5. [1]", "Next sentence."],
        )

    def test_reference_sections_code_and_tables_are_not_claims(self):
        result = self.build(
            "正文。\n```text\n忽略代码。\n```\n| 表格 | 内容 |\n## 参考文献\n- [1] docs/a.md\n## 后续\n另一段。"
        )
        self.assertEqual([c["text"] for c in result["claims"]], ["正文。", "另一段。"])
        self.assertIn("unsupported_blocks_skipped", result["limitations"])

    def test_no_sources_does_not_create_links(self):
        result = self.build(fused_context={"evidence": []})
        self.assertEqual(result["retrieval_state"], "empty")
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["claims"][0]["evidence_links"], [])

    def test_standalone_citation_is_not_a_claim(self):
        self.assertEqual(self.build("[1]\n[来源: docs/a.md]")["claims"], [])

    def test_appended_disclaimer_is_not_a_medical_claim(self):
        result = self.build(
            "正文。\n\n---\n⚠️ **医疗免责声明**\n\n系统提示第一句。系统提示第二句。"
        )
        self.assertEqual([c["text"] for c in result["claims"]], ["正文。"])

    def test_missing_and_error_retrieval_remain_distinct(self):
        self.assertEqual(self.build(fused_context=None)["retrieval_state"], "missing")
        self.assertEqual(
            self.build(fused_context={"status": "error"})["retrieval_state"], "error"
        )

    def test_graph_records_are_not_original_quotes(self):
        source = self.build()["sources"][1]
        self.assertEqual(source["text_kind"], "structured_record")
        self.assertIsNone(source["excerpt"])
        self.assertIsNone(source["location"]["chunk_id"])
        self.assertIsNone(source["source_file"])

    def test_only_returned_metadata_is_preserved(self):
        data = context()
        data["evidence"][0]["payload"].update(
            {
                "title": "合成标题",
                "institution": "合成机构",
                "version": "v1",
                "published_at": "2026-01-01",
                "url": "https://example.org/source",
                "page": 7,
            }
        )
        source = self.build(fused_context=data)["sources"][0]
        self.assertEqual(source["metadata"]["institution"], "合成机构")
        self.assertEqual(source["location"]["page"], 7)
        self.assertEqual(self.build()["sources"][0]["metadata"]["institution"], None)

    def test_unknown_file_is_missing_and_not_an_authority(self):
        data = context()
        data["evidence"][0]["payload"]["file_path"] = "unknown"
        self.assertIsNone(self.build(fused_context=data)["sources"][0]["source_file"])

    def test_numeric_citation_links_only_exact_file_candidates(self):
        result = self.build(
            "候选结论。[1]",
            citations={"reference_items": [{"index": 1, "source_file": "docs/a.md"}]},
        )
        claim = result["claims"][0]
        self.assertEqual(claim["evidence_links"][0]["source_id"], "S1")
        self.assertEqual(claim["evidence_links"][0]["basis"], "explicit_citation_file")
        self.assertEqual(claim["verification"]["status"], "unverified")
        self.assertEqual(
            claim["evidence_links"][0]["verification"]["status"], "unverified"
        )

    def test_entity_name_and_grounded_ratio_do_not_create_links(self):
        result = self.build(
            "合成原文甲。[1]",
            citations={
                "grounded_ratio": 1,
                "reference_items": [{"index": 1, "entity_name": "合成原文甲"}],
            },
        )
        self.assertEqual(result["claims"][0]["evidence_links"], [])
        self.assertEqual(result["claims"][0]["unresolved_citations"], ["[1]"])

    def test_same_basename_different_path_cannot_link(self):
        result = self.build(
            "候选。[1]",
            citations={"reference_items": [{"index": 1, "source_file": "other/a.md"}]},
        )
        self.assertEqual(result["claims"][0]["evidence_links"], [])

    def test_numbered_citation_error_and_bool_index_do_not_link(self):
        for citations in (
            {
                "error": "synthetic",
                "reference_items": [{"index": 1, "source_file": "docs/a.md"}],
            },
            {"reference_items": [{"index": True, "source_file": "docs/a.md"}]},
        ):
            self.assertEqual(
                self.build("候选。[1]", citations=citations)["claims"][0][
                    "evidence_links"
                ],
                [],
            )

    def test_missing_original_location_is_not_invented(self):
        source = self.build()["sources"][0]
        self.assertEqual(source["location"]["chunk_id"], "a")
        self.assertIsNone(source["location"]["page"])
        self.assertIsNone(source["location"]["section"])

    def test_failed_retrieval_cannot_reuse_stale_sources(self):
        data = context()
        data["status"] = "error"
        result = self.build("候选。[来源: docs/a.md]", fused_context=data)
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["claims"][0]["evidence_links"], [])

    def test_source_limit_cannot_leave_dangling_links(self):
        data = {
            "evidence": [
                dict(context()["evidence"][0], id=f"chunk::{i}") for i in range(105)
            ]
        }
        result = self.build("候选。[来源: docs/a.md]", fused_context=data)
        self.assertTrue(result["extraction"]["sources_truncated"])
        self.assertEqual(result["extraction"]["source_count"], 105)
        self.assertEqual(len(result["sources"]), 100)
        self.assertEqual(
            {link["source_id"] for link in result["claims"][0]["evidence_links"]},
            {source["id"] for source in result["sources"]},
        )

    def test_refusal_keeps_actual_retrieval_state_without_medical_claims(self):
        result = self.build(decision={"decision": "refuse"})
        self.assertEqual(result["retrieval_state"], "available")
        self.assertEqual(result["claims"], [])
        self.assertEqual(result["sources"], [])

    def test_ambiguous_duplicate_number_cannot_link(self):
        result = self.build(
            "候选。[1]",
            citations={
                "reference_items": [
                    {"index": 1, "source_file": "docs/a.md"},
                    {"index": 1, "source_file": "other/a.md"},
                ]
            },
        )
        self.assertEqual(result["claims"][0]["evidence_links"], [])

    def test_source_tag_uses_exact_returned_path(self):
        result = self.build("候选。[来源: docs/a.md]")
        self.assertEqual(result["claims"][0]["evidence_links"][0]["source_id"], "S1")

    def test_each_sentence_keeps_its_own_citations(self):
        result = self.build(
            "第一句。[1] 第二句。",
            citations={"reference_items": [{"index": 1, "source_file": "docs/a.md"}]},
        )
        self.assertEqual(len(result["claims"][0]["evidence_links"]), 1)
        self.assertEqual(result["claims"][1]["evidence_links"], [])

    def test_all_chunks_from_cited_file_are_candidates_only(self):
        data = context()
        extra = copy.deepcopy(data["evidence"][0])
        extra["id"] = "chunk::b"
        extra["payload"]["chunk_id"] = "b"
        data["evidence"].append(extra)
        result = self.build("候选。[来源: docs/a.md]", fused_context=data)
        self.assertEqual(len(result["claims"][0]["evidence_links"]), 2)
        self.assertTrue(
            all(
                link["verification"]["status"] == "unverified"
                for link in result["claims"][0]["evidence_links"]
            )
        )

    def test_refusal_replacement_blocked_and_emergency_have_no_medical_claims(self):
        for kwargs in (
            {"safety_level": "blocked"},
            {"safety_level": "emergency"},
            {"decision": {"decision": "refuse"}},
            {"decision": {"is_final_refusal": True}},
            {"decision": {"reason_code": "UNSAFE_ANSWER_REPLACEMENT"}},
            {"decision": {"reason_code": "EMERGENCY_ESCALATION"}},
        ):
            with self.subTest(kwargs=kwargs):
                result = self.build("这是应被替换的原始内容。", **kwargs)
                self.assertEqual(result["status"], "not_applicable")
                self.assertEqual(result["claims"], [])
                self.assertEqual(result["sources"], [])

    def test_no_citation_does_not_mean_unsupported(self):
        claim = self.build()["claims"][0]
        self.assertEqual(claim["verification"]["status"], "unverified")
        self.assertEqual(claim["applicability"]["status"], "not_assessed")

    def test_limits_are_reported_without_altering_candidate_text(self):
        result = self.build("\n".join(f"合成第{i}条。" for i in range(30)))
        self.assertEqual(len(result["claims"]), 24)
        self.assertTrue(result["extraction"]["truncated"])
        self.assertEqual(result["extraction"]["candidate_count"], 30)

    def test_excerpt_offsets_reproduce_returned_chunk_and_report_truncation(self):
        data = context()
        content = "🧪合成" * 600
        data["evidence"][0]["payload"]["content"] = content
        source = self.build(fused_context=data)["sources"][0]
        location = source["location"]
        self.assertEqual(
            content[location["start"] : location["end"]], source["excerpt"]
        )
        self.assertTrue(source["excerpt_truncated"])

    def test_malformed_or_blank_items_do_not_create_original_sources(self):
        result = self.build(
            fused_context={
                "evidence": [
                    None,
                    {},
                    {"kind": "lightrag_chunk", "payload": {"content": " "}},
                ]
            }
        )
        self.assertEqual(result["sources"], [])

    def test_deterministic_json_and_inputs_unchanged(self):
        data = context()
        before = copy.deepcopy(data)
        first = self.build(fused_context=data)
        self.assertEqual(first, self.build(fused_context=data))
        self.assertEqual(data, before)
        self.assertEqual(json.loads(json.dumps(first, ensure_ascii=False)), first)

    def test_empty_answer_has_explicit_empty_status(self):
        result = self.build(" ")
        self.assertEqual(result["status"], "empty")
        self.assertEqual(result["claims"], [])


if __name__ == "__main__":
    unittest.main()
