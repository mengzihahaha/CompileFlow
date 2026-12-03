import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from retrieval.importing import CorpusImportError
from retrieval.models import BatchImportRequest, ImportedFile, ImportGroup
from retrieval.store import CorpusStore


def make_store():
    tmp = tempfile.TemporaryDirectory()
    path = Path(tmp.name) / "corpus.json"
    store = CorpusStore(path=path)
    return tmp, store


def group(key, mode, files, source_id=None, title=None):
    return ImportGroup(key=key, mode=mode, source_id=source_id, title=title, files=files)


class ImportPreviewTests(unittest.TestCase):
    def setUp(self):
        self._tmp, self.store = make_store()

    def tearDown(self):
        self._tmp.cleanup()

    def test_preview_new_topic_reports_added(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="a.md", text="# 引言\n这是引言内容。"),
        ], title="统计学基础")])
        result = self.store.preview_import(request)
        self.assertTrue(result["preview_token"])
        self.assertEqual(result["groups"][0]["source_title"], "统计学基础")
        self.assertEqual(result["groups"][0]["files"][0]["status"], "added")
        self.assertEqual(result["counts"]["chunks"], 1)

    def test_commit_creates_topic_files_and_sections(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="notes/a.md", text="# 第一章\n样本方差。\n## 1.1 分母\n用 n-1。"),
        ], title="统计学基础")])
        preview = self.store.preview_import(request)
        result = self.store.import_batch(request, preview_token=preview["preview_token"])
        self.assertEqual(result["imported"], 2)
        source_id = result["groups"][0]["source_id"]
        doc = self.store.get_document(source_id)
        self.assertEqual(doc.title, "统计学基础")
        files = [f for f in self.store.files if f.source_id == source_id]
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].relative_path, "notes/a.md")
        self.assertEqual(files[0].chunk_count, 2)
        sections = sorted(c.section for c in self.store.chunks if c.source_id == source_id)
        self.assertEqual(sections, ["第一章", "第一章 / 1.1 分母"])

    def test_preview_still_writes_nothing(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="a.md", text="正文。"),
        ], title="统计学基础")])
        before = len(self.store.documents)
        self.store.preview_import(request)
        self.assertEqual(len(self.store.documents), before)
        self.assertEqual(self.store.get_document("topic-any"), None)

    def test_duplicate_title_conflicts(self):
        self.store.add_document(__import__("retrieval.models", fromlist=["SourceDocument"]).SourceDocument(
            id="stats", title="统计学基础", description=""))
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="a.md", text="正文。"),
        ], title="统计学基础")])
        with self.assertRaises(CorpusImportError) as caught:
            self.store.preview_import(request)
        self.assertEqual(caught.exception.status_code, 409)

    def test_duplicate_path_is_skipped_not_fatal(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="a.md", text="样本方差用 n-1。", relative_path="a.md"),
            ImportedFile(name="a.md", text="重复的文件内容。", relative_path="a.md"),
        ], title="统计学基础")])
        preview = self.store.preview_import(request)
        statuses = [f["status"] for f in preview["groups"][0]["files"]]
        self.assertEqual(statuses, ["added", "conflict"])
        result = self.store.import_batch(request, preview_token=preview["preview_token"])
        self.assertEqual(result["imported"], 1)
        source_id = result["groups"][0]["source_id"]
        chunks = [c for c in self.store.chunks if c.source_id == source_id]
        self.assertEqual(len(chunks), 1)
        self.assertIn("n-1", chunks[0].text)

    def test_missing_existing_topic_returns_404(self):
        request = BatchImportRequest(groups=[group("g1", "existing", [
            ImportedFile(name="a.md", text="正文。"),
        ], source_id="does-not-exist")])
        with self.assertRaises(CorpusImportError) as caught:
            self.store.preview_import(request)
        self.assertEqual(caught.exception.status_code, 404)


class ImportDedupTests(unittest.TestCase):
    def setUp(self):
        self._tmp, self.store = make_store()
        self.store.add_document(__import__("retrieval.models", fromlist=["SourceDocument"]).SourceDocument(
            id="stats", title="统计学基础", description=""))
        first = BatchImportRequest(groups=[group("g1", "existing", [
            ImportedFile(name="a.md", text="样本方差用 n-1。"),
        ], source_id="stats")])
        preview = self.store.preview_import(first)
        self.store.import_batch(first, preview_token=preview["preview_token"])

    def tearDown(self):
        self._tmp.cleanup()

    def test_same_content_is_unchanged(self):
        request = BatchImportRequest(groups=[group("g1", "existing", [
            ImportedFile(name="a.md", text="样本方差用 n-1。"),
        ], source_id="stats")])
        result = self.store.preview_import(request)
        self.assertEqual(result["groups"][0]["files"][0]["status"], "unchanged")
        self.assertEqual(self.store.import_batch(request, preview_token=result["preview_token"])["imported"], 0)

    def test_changed_content_conflicts_by_default(self):
        request = BatchImportRequest(groups=[group("g1", "existing", [
            ImportedFile(name="a.md", text="样本方差用 n-1，总体用 n。"),
        ], source_id="stats")])
        result = self.store.preview_import(request)
        self.assertEqual(result["groups"][0]["files"][0]["status"], "conflict")

    def test_replace_updates_existing_file(self):
        request = BatchImportRequest(groups=[group("g1", "existing", [
            ImportedFile(name="a.md", text="总体方差用 n。"),
        ], source_id="stats")], on_conflict="replace")
        preview = self.store.preview_import(request)
        result = self.store.import_batch(request, preview_token=preview["preview_token"])
        self.assertEqual(result["imported"], 1)
        chunks = [c for c in self.store.chunks if c.source_id == "stats"]
        self.assertEqual(len(chunks), 1)
        self.assertIn("总体方差", chunks[0].text)


class ImportPdfTests(unittest.TestCase):
    def setUp(self):
        self._tmp, self.store = make_store()

    def tearDown(self):
        self._tmp.cleanup()

    def test_page_chunks_carry_page_and_locator(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(
                name="讲义.pdf", text="", media_type="application/pdf", page_count=2,
                pages=[
                    __import__("retrieval.models", fromlist=["ImportedPage"]).ImportedPage(number=1, text="第一页内容。"),
                    __import__("retrieval.models", fromlist=["ImportedPage"]).ImportedPage(number=2, text="第二页内容。"),
                ],
            ),
        ], title="讲义")])
        preview = self.store.preview_import(request)
        result = self.store.import_batch(request, preview_token=preview["preview_token"])
        self.assertEqual(result["imported"], 2)
        source_id = result["groups"][0]["source_id"]
        chunks = sorted((c for c in self.store.chunks if c.source_id == source_id), key=lambda c: c.page)
        self.assertEqual([c.page for c in chunks], [1, 2])
        self.assertIn("第 1 页", chunks[0].locator)
        self.assertEqual(chunks[0].file_path, "讲义.pdf")

    def test_pending_pages_need_recognition(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="scan.pdf", text="", media_type="application/pdf", page_count=3, pending_pages=[1, 2, 3]),
        ], title="扫描")])
        result = self.store.preview_import(request)
        self.assertEqual(result["groups"][0]["files"][0]["status"], "needs_recognition")


class ImportCommitTests(unittest.TestCase):
    def setUp(self):
        self._tmp, self.store = make_store()

    def tearDown(self):
        self._tmp.cleanup()

    def test_stale_preview_token_is_rejected(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="a.md", text="正文。"),
        ], title="统计学基础")])
        with self.assertRaises(CorpusImportError) as caught:
            self.store.import_batch(request, preview_token="stale")
        self.assertEqual(caught.exception.status_code, 409)

    def test_commit_without_token_is_allowed(self):
        request = BatchImportRequest(groups=[group("g1", "new", [
            ImportedFile(name="a.md", text="正文。"),
        ], title="统计学基础")])
        result = self.store.import_batch(request)
        self.assertEqual(result["imported"], 1)


if __name__ == "__main__":
    unittest.main()
