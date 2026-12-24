"""Topic source, retrieval scope and relationship traceability contracts."""

import copy
import hashlib
import unittest

from src.knowledge_topics import (
    source_change_impact,
    topic_catalog_rows,
    topic_chunks,
    topic_data,
    topic_prompt,
    topic_relations,
)
from src.retrieval_prompt import prepare_retrieval_prompt


class TestKnowledgeTopics(unittest.TestCase):
    def test_source_version_change_requires_whole_topic_review(self) -> None:
        from scripts.audit_topic_sources import PageText

        page = PageText()
        page.feed("<p>A <a href='x'>linked word</a>.</p><p>Next.</p>")
        self.assertIn("linked word.", "".join(page.parts))
        previous = {
            "sources": [
                {"topic_id": "hypertension", "source": {"version": "old"}, "facts": []}
            ]
        }
        result = source_change_impact(previous)[0]
        self.assertTrue(result["source_metadata_changed"])
        self.assertEqual(
            result["changed_or_new_fact_ids"], ["HTN-01", "HTN-02", "HTN-03"]
        )

    def test_changed_quote_flags_only_dependent_relationships(self) -> None:
        snapshot = {
            "sources": [
                {
                    "facts": [
                        {
                            "id": f["id"],
                            "quote_sha256": hashlib.sha256(
                                f["quote"].encode()
                            ).hexdigest(),
                        }
                        for t in topic_data()["topics"]
                        for f in t["facts"]
                    ]
                }
            ]
        }
        self.assertEqual(source_change_impact(snapshot), [])
        snapshot["sources"][0]["facts"][2]["quote_sha256"] = "changed"
        result = source_change_impact(snapshot)
        self.assertEqual(result[0]["changed_or_new_fact_ids"], ["HTN-03"])
        self.assertEqual(len(result[0]["affected_relations"]), 1)
        self.assertIn("v3-dev-hypertension", result[0]["required_checks"])

    def test_installed_topics_have_complete_official_provenance(self) -> None:
        data = topic_data()
        self.assertEqual(len(data["topics"]), 32)
        facts = [fact for topic in data["topics"] for fact in topic["facts"]]
        self.assertEqual(len(facts), 99)
        self.assertEqual(len({f["id"] for f in facts}), 99)
        for topic in data["topics"]:
            for key in ("institution", "url", "published_at", "version", "accessed_at"):
                self.assertTrue(topic["source"][key])
            self.assertTrue(topic["source"]["url"].startswith(("https://www.cdc.gov/", "https://www.fda.gov/", "https://www.cfsa.net.cn/", "https://wjw.ah.gov.cn/", "https://www.gov.cn/", "https://www.cnsoc.org/")))
            self.assertTrue(topic["scope"])
        self.assertIn("No CDC", data["usage_conditions"])

    def test_retrieval_only_matches_topic_and_returns_copy(self) -> None:
        self.assertEqual(topic_chunks("普通感冒"), [])
        chunks = topic_chunks("高血压是什么")
        self.assertEqual(len(chunks), 3)
        self.assertTrue(all(c["chunk_id"].startswith("topic-HTN") for c in chunks))
        chunks[0]["content"] = "changed"
        self.assertNotEqual(topic_chunks("高血压")[0]["content"], "changed")

    def test_prompt_preserves_literal_quotes_and_scope(self) -> None:
        prompt, chunks = topic_prompt("2型糖尿病")
        rendered = prepare_retrieval_prompt(prompt).format(
            context_data="synthetic retrieval", response_type="text", user_prompt=""
        )
        for chunk in chunks:
            self.assertIn(chunk["content"], rendered)
            self.assertIn(chunk["file_path"], rendered)
            self.assertIn(chunk["scope"], rendered)

    def test_relations_keep_source_quote_and_never_assume_inevitability(self) -> None:
        records = topic_relations()
        self.assertEqual(len(records), 95)
        self.assertEqual(records[0]["relation"], "INCREASES_RISK_OF")
        self.assertIn("不表示必然", records[0]["meaning"])
        for record in records:
            self.assertEqual(
                record["source_fingerprint"],
                hashlib.sha256(record["quote"].encode()).hexdigest(),
            )
            self.assertIn(
                record["review_status"], "source_checked_not_clinically_reviewed"
            )

    def test_catalog_uses_actual_source_dates_not_local_sorting_date(self) -> None:
        rows = topic_catalog_rows()
        self.assertEqual(rows[1]["published_at"], "2024-05-15")
        self.assertNotEqual(rows[1]["curated_updated_at"], rows[1]["published_at"])
        self.assertEqual(rows[1]["missing_fields"], [])

    def test_editing_returned_relationship_does_not_mutate_topic_data(self) -> None:
        before = copy.deepcopy(topic_data())
        relation = topic_relations()[0]
        relation["source"]["title"] = "changed"
        self.assertEqual(topic_data(), before)
