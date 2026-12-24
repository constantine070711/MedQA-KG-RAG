"""Installation must preserve existing stores and omit response histories."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.prepare_v3_install import CACHE_FILES, copy_cache


class TestCachePreparation(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.source = Path(self.directory.name) / "source"
        self.source.mkdir()
        self.destination = Path(self.directory.name) / "destination"
        for name in CACHE_FILES:
            (self.source / name).write_text(json.dumps({"fixture": "index"}), encoding="utf-8")
        (self.source / CACHE_FILES[0]).write_text(
            '<graphml xmlns="http://graphml.graphdrawing.org/xmlns"><graph>'
            '<node id="a"/><node id="b"/><edge source="a" target="b"/>'
            '</graph></graphml>', encoding="utf-8")

    def test_copies_index_without_private_response_cache(self):
        (self.source / "kv_store_llm_response_cache.json").write_text("private")
        self.assertEqual(copy_cache(self.source, self.destination), len(CACHE_FILES))
        self.assertEqual({p.name for p in self.destination.iterdir()}, set(CACHE_FILES))
        self.assertTrue((self.source / "kv_store_llm_response_cache.json").exists())

    def test_refuses_existing_destination_without_modifying_it(self):
        self.destination.mkdir()
        marker = self.destination / "preserve.txt"
        marker.write_text("existing")
        with self.assertRaises(FileExistsError):
            copy_cache(self.source, self.destination)
        self.assertEqual(marker.read_text(), "existing")
        self.assertEqual(len(list(self.destination.iterdir())), 1)

    def test_rejects_incomplete_index_before_writing(self):
        (self.source / "vdb_chunks.json").unlink()
        with self.assertRaises(ValueError):
            copy_cache(self.source, self.destination)
        self.assertFalse(self.destination.exists())
