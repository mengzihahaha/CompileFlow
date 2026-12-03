import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from retrieval.models import ImportedFile, SourceChunk, SourceDocument
from retrieval.store import CorpusStore


class CorpusStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "corpus.json"
        self.store = CorpusStore(path=self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_seeded_corpus_has_expected_coverage(self):
        self.assertGreaterEqual(len(self.store.chunks), 20)
        self.assertGreaterEqual(len(self.store.documents), 5)
        self.assertTrue(self.path.exists())

    def test_add_document_then_chunk_roundtrip_and_persist(self):
        self.store.add_document(SourceDocument(
            id="graphics", title="图形学基础", description="自编测试主题",
        ))
        chunk = SourceChunk(
            id="graphics-01", source_id="graphics",
            locator="图形学 / 光栅化", text="光栅化把矢量图元转换为像素缓冲区。",
        )
        self.store.add_chunk(chunk)
        self.assertEqual(self.store.get_chunk("graphics-01"), chunk)

        reloaded = CorpusStore(path=self.path)
        self.assertEqual(reloaded.get_chunk("graphics-01"), chunk)
        self.assertEqual(reloaded.get_document("graphics").title, "图形学基础")

    def test_add_chunk_requires_existing_document(self):
        with self.assertRaises(ValueError):
            self.store.add_chunk(SourceChunk(
                id="x-01", source_id="missing", locator="l", text="t",
            ))

    def test_add_duplicate_id_raises(self):
        with self.assertRaises(ValueError):
            self.store.add_chunk(SourceChunk(
                id="lex-01", source_id="compiler-front-end", locator="l", text="t",
            ))

    def test_new_chunk_becomes_retrievable(self):
        self.store.add_document(SourceDocument(
            id="graphics", title="图形学基础", description="自编测试主题",
        ))
        self.store.add_chunk(SourceChunk(
            id="graphics-01", source_id="graphics",
            locator="图形学 / 光栅化", text="光栅化把矢量图元转换为像素缓冲区。",
        ))
        results = self.store.search("光栅化如何转换图元", source_ids=["graphics"])
        self.assertTrue(results)
        self.assertEqual(results[0].id, "cite-graphics-01")

    def test_remove_chunk_updates_index(self):
        self.store.remove_chunk("lex-01")
        self.assertIsNone(self.store.get_chunk("lex-01"))
        self.assertNotIn("lex-01", [item.id for item in self.store.chunks])

    def test_remove_document_removes_its_chunks(self):
        self.store.add_document(SourceDocument(
            id="graphics", title="图形学基础", description="自编测试主题",
        ))
        self.store.add_chunk(SourceChunk(
            id="graphics-01", source_id="graphics", locator="l", text="t",
        ))
        self.store.remove_document("graphics")
        self.assertIsNone(self.store.get_document("graphics"))
        self.assertIsNone(self.store.get_chunk("graphics-01"))

    def test_import_files_creates_chunks_from_names(self):
        result = self.store.import_files(None, "统计学基础", [
            ImportedFile(name="样本方差.md", text="样本方差用 n-1 作分母。"),
            ImportedFile(name="总体方差.txt", text="总体方差用 n 作分母。"),
            ImportedFile(name="空白.md", text="  \n "),
        ])
        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["skipped"], ["空白.md"])
        source_id = result["source_id"]
        self.assertEqual(self.store.get_document(source_id).title, "统计学基础")
        chunks = [c for c in self.store.chunks if c.source_id == source_id]
        self.assertEqual(sorted(c.locator for c in chunks), ["总体方差", "样本方差"])
        hits = self.store.search("样本方差为什么除以 n-1", source_ids=[source_id])
        self.assertTrue(hits and "n-1" in hits[0].quote)

    def test_import_into_existing_document(self):
        self.store.add_document(SourceDocument(id="graphics", title="图形学", description=""))
        result = self.store.import_files("graphics", None, [
            ImportedFile(name="光栅化.md", text="光栅化把矢量图元转为像素。"),
        ])
        self.assertEqual(result["source_id"], "graphics")
        self.assertEqual(result["imported"], 1)
        self.assertEqual(self.store.get_document("graphics").title, "图形学")


if __name__ == "__main__":
    unittest.main()
