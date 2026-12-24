"""Source inventory and exact-text recovery tests, without model or DB calls."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from src.source_catalog import catalog_response, enrich_source_provenance, scan_sources


class TestSourceCatalog(unittest.TestCase):
    def test_committed_snapshot_matches_installed_curated_inventory(self) -> None:
        path = Path(__file__).resolve().parents[1] / "data/source-catalog.json"
        self.assertEqual(
            json.loads(path.read_text(encoding="utf-8")), catalog_response()
        )

    def test_real_inventory_marks_unknown_metadata_and_review(self) -> None:
        result = catalog_response()
        self.assertEqual(len(result["sources"]), 46)
        self.assertEqual(len({row["id"] for row in result["sources"]}), 46)
        for row in [r for r in result["sources"] if r["entity_type"] != "topic"]:
            self.assertIsNone(row["institution"])
            self.assertIsNone(row["published_at"])
            self.assertEqual(row["review_status"], "not_professionally_reviewed")
            self.assertNotEqual(row["curated_updated_at"], row["published_at"])

    def test_endpoint_does_not_expose_absolute_paths_or_document_content(self) -> None:
        with TestClient(app) as client:
            response = client.get("/api/sources")
        self.assertEqual(response.status_code, 200)
        row = response.json()["sources"][0]
        self.assertTrue(row["id"].startswith("data/raw/"))
        self.assertNotIn("content", row)
        self.assertNotIn("D:", response.text)

    def test_missing_directory_returns_empty(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(scan_sources(Path(directory)), [])

    def test_exact_document_recovery_is_immutable_and_only_trims_edges(self) -> None:
        root = Path(__file__).resolve().parents[1]
        row = catalog_response()["sources"][0]
        content = (root / row["id"]).read_text(encoding="utf-8")
        data = {
            "evidence": [
                {
                    "kind": "lightrag_chunk",
                    "payload": {
                        "file_path": "unknown_source",
                        "content": content.strip(),
                    },
                }
            ]
        }
        before = copy.deepcopy(data)
        result = enrich_source_provenance(data)
        payload = result["evidence"][0]["payload"]
        self.assertEqual(payload["file_path"], row["id"])
        self.assertEqual(payload["provenance_method"], "exact_full_document_sha256")
        self.assertEqual(data, before)
        self.assertIsNone(payload["institution"])

    def test_ambiguous_content_cannot_restore_source(self) -> None:
        row = catalog_response()["sources"][0]
        text = (Path(__file__).resolve().parents[1] / row["id"]).read_text(
            encoding="utf-8"
        )
        data = {"evidence": [{"kind": "lightrag_chunk", "payload": {"content": text}}]}
        with patch(
            "src.source_catalog.source_catalog",
            return_value=(row, dict(row, id="other.md")),
        ):
            result = enrich_source_provenance(data)
        self.assertNotIn("file_path", result["evidence"][0]["payload"])

    def test_partial_content_or_different_explicit_path_cannot_be_enriched(
        self,
    ) -> None:
        row = catalog_response()["sources"][0]
        text = (Path(__file__).resolve().parents[1] / row["id"]).read_text(
            encoding="utf-8"
        )
        for content, path in (
            (text[:80], "unknown_source"),
            (text, "other.md"),
            (text.replace("source:", "source :"), "unknown_source"),
        ):
            data = {
                "evidence": [
                    {
                        "kind": "lightrag_chunk",
                        "payload": {"content": content, "file_path": path},
                    }
                ]
            }
            self.assertEqual(enrich_source_provenance(data), data)

    def test_catalog_result_cannot_mutate_cached_inventory(self) -> None:
        result = catalog_response()
        result["sources"][0]["title"] = "changed"
        self.assertNotEqual(catalog_response()["sources"][0]["title"], "changed")


if __name__ == "__main__":
    unittest.main()
