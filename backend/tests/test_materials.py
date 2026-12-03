import os
import sys
import unittest
from io import BytesIO

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
from materials.extract import MaterialError, prepare_material, selected_pages, _clean_pdf_text
from materials.models import MaterialPage


def make_image():
    buffer = BytesIO()
    Image.new("RGB", (40, 30), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def make_pdf(text=True):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    if text:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 150 Td (Course notes about matrices and projection.) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class MaterialTests(unittest.TestCase):
    def test_image_is_normalized_and_keeps_source_name(self):
        material = prepare_material("notes/formula.png", make_image())
        self.assertEqual(material.name, "formula.png")
        self.assertTrue(material.pages[0].image_data_url.startswith("data:image/jpeg;base64,"))

    def test_pdf_text_and_page_number_are_preserved(self):
        material = prepare_material("course.pdf", make_pdf())
        self.assertEqual(material.page_count, 1)
        self.assertIn("matrices", material.pages[0].text)
        self.assertIsNone(material.pages[0].image_data_url)

    def test_scanned_pdf_becomes_images_with_explicit_notice(self):
        material = prepare_material("scan.pdf", make_pdf(text=False))
        self.assertTrue(material.pages[0].image_data_url)
        self.assertIn("扫描件", " ".join(material.notes))

    def test_pdf_image_option_renders_requested_page(self):
        material = prepare_material("course.pdf", make_pdf(), include_images=True, page_spec="1")
        self.assertTrue(material.pages[0].image_data_url)
        self.assertIn("matrices", material.pages[0].text)

    def test_text_chunking_and_truncation_are_explicit(self):
        material = prepare_material("notes.md", ("a" * 70000).encode())
        self.assertEqual(sum(len(page.text) for page in material.pages), 60000)
        self.assertTrue(any("60,000" in note for note in material.notes))

    def test_invalid_files_and_ranges_have_controlled_errors(self):
        for name, data in [("bad.pdf", b"not a pdf"), ("bad.png", b"not an image"), ("bad.exe", b"x")]:
            with self.subTest(name=name), self.assertRaises(MaterialError):
                prepare_material(name, data)
        for spec in ["0", "4", "1-99999999", "abc"]:
            with self.subTest(spec=spec), self.assertRaises(MaterialError):
                selected_pages(spec, 3)

    def test_remote_image_urls_are_rejected(self):
        with self.assertRaises(ValueError):
            MaterialPage(number=1, image_data_url="https://example.test/image.png")

    def test_upload_endpoint_accepts_pdf(self):
        response = TestClient(app).post("/api/v1/materials/prepare", files={"file": ("course.pdf", make_pdf(), "application/pdf")})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["pages"][0]["number"], 1)

    def test_pdf_clean_merges_cjk_line_wraps(self):
        cleaned = _clean_pdf_text("重点关\n注工作日的患者，相邻患者到达间\n隔小于5分钟。")
        self.assertIn("重点关注", cleaned)
        self.assertIn("到达间隔", cleaned)
        self.assertNotIn("到达间\n隔", cleaned)

    def test_pdf_clean_maps_math_alnum_to_ascii(self):
        cleaned = _clean_pdf_text("\U0001d441\U0001d441 \U0001d461\U0001d461 : [0, \U0001d461\U0001d461)")
        self.assertIn("N", cleaned)
        self.assertIn("t", cleaned)
        self.assertNotIn("\U0001d441", cleaned)
        self.assertNotIn("\U0001d461", cleaned)

    def test_pdf_clean_preserves_english_words(self):
        cleaned = _clean_pdf_text("Course notes about matrices and\nprojection.")
        self.assertIn("matrices", cleaned)
        self.assertIn("projection", cleaned)


if __name__ == "__main__":
    unittest.main()
