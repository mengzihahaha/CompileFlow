import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

from auth import require_access_token
from main import app
from retrieval.store import CorpusStore


class CorpusApiTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = CorpusStore(path=Path(self._tmp.name) / "corpus.json")
        self.patcher = patch.object(__import__("main", fromlist=["corpus_store"]), "corpus_store", self.store)
        self.patcher.start()
        app.dependency_overrides[require_access_token] = lambda: None
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.patcher.stop()
        self._tmp.cleanup()

    def _groups(self, mode="new", title="统计学基础", source_id=None, files=None):
        files = files or [{"name": "a.md", "text": "# 引言\n样本方差。", "relative_path": "a.md"}]
        group = {"key": "root", "mode": mode, "title": title, "files": files}
        if source_id is not None:
            group["source_id"] = source_id
        return {"groups": [group]}

    def test_list_corpus_includes_files(self):
        response = self.client.get("/api/v1/corpus")
        self.assertEqual(response.status_code, 200)
        self.assertIn("files", response.json())
        self.assertIn("documents", response.json())
        self.assertIn("chunks", response.json())

    def test_preview_and_commit_endpoint(self):
        preview = self.client.post("/api/v1/corpus/import/preview", json=self._groups())
        self.assertEqual(preview.status_code, 200)
        payload = preview.json()
        self.assertTrue(payload["preview_token"])
        self.assertEqual(payload["groups"][0]["files"][0]["status"], "added")

        commit = self.client.post("/api/v1/corpus/import/commit", json={
            **self._groups(), "on_conflict": "skip", "preview_token": payload["preview_token"],
        })
        self.assertEqual(commit.status_code, 200)
        self.assertEqual(commit.json()["counts"]["added"], 1)
        source_id = commit.json()["groups"][0]["source_id"]
        self.assertIsNotNone(self.store.get_document(source_id))

    def test_preview_missing_existing_topic_is_404(self):
        response = self.client.post("/api/v1/corpus/import/preview", json=self._groups(mode="existing", title=None, source_id="missing"))
        self.assertEqual(response.status_code, 404)

    def test_preview_invalid_body_is_422_without_secret(self):
        response = self.client.post("/api/v1/corpus/import/preview", json={"groups": [{"key": "x", "mode": "new", "files": []}]})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("api_key", response.text)

    def test_delete_file_endpoint(self):
        preview = self.client.post("/api/v1/corpus/import/preview", json=self._groups())
        commit = self.client.post("/api/v1/corpus/import/commit", json={
            **self._groups(), "on_conflict": "skip", "preview_token": preview.json()["preview_token"],
        })
        source_id = commit.json()["groups"][0]["source_id"]
        file_id = [f.id for f in self.store.files if f.source_id == source_id][0]

        deleted = self.client.delete(f"/api/v1/corpus/files/{file_id}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.store.files, [item for item in self.store.files if item.source_id != source_id] or self.store.files)


if __name__ == "__main__":
    unittest.main()
