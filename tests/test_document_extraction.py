"""Tests for document extraction across PPTX, DOCX, TXT, MD, PDF, and unsupported types."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_helpers import create_sample_docx, create_sample_pptx
from scripts.extract_documents import extract_document


class TestDocumentExtraction(unittest.TestCase):
    def test_pptx_extraction_and_slide_numbering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pptx_path = create_sample_pptx(
                Path(tmp) / "ML_Unit_3_Slides.pptx",
                [
                    ("ID3 Algorithm", ["Lecturer: Dr. Rao", "Entropy = -sum(p * log2(p))"], "Important for 5 marks"),
                    ("Information Gain", ["Gain(S, A) = Entropy(S) - weighted entropy"], ""),
                ],
            )
            res = extract_document(pptx_path, subject="Machine Learning")
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["unit"], "Unit 3")
            self.assertEqual(res["lecturer"], "Dr. Rao")
            self.assertEqual(res["section_count"], 2)
            self.assertEqual(res["sections"][0]["label"], "Slide 1")
            self.assertEqual(res["sections"][0]["title"], "ID3 Algorithm")
            self.assertIn("Speaker Notes", res["sections"][0]["text"])
            self.assertEqual(res["sections"][1]["label"], "Slide 2")

    def test_docx_and_markdown_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = create_sample_docx(
                Path(tmp) / "CN_Unit_1.docx",
                ["OSI Model", "Seven layers from Physical to Application."],
            )
            res_docx = extract_document(docx_path, subject="Computer Networks", unit="Unit 1")
            self.assertEqual(res_docx["status"], "ok")
            self.assertIn("Seven layers", res_docx["sections"][0]["text"])

            md_path = Path(tmp) / "notes.md"
            md_path.write_text("# Softmax\nConverts logits to probabilities.\n## Cross Entropy\nLoss function.", encoding="utf-8")
            res_md = extract_document(md_path, subject="Deep Learning", unit="Unit 2")
            self.assertEqual(res_md["status"], "ok")
            self.assertEqual(res_md["section_count"], 2)
            self.assertEqual(res_md["sections"][1]["title"], "Cross Entropy")

    def test_pdf_extraction_if_available(self) -> None:
        try:
            import fitz  # type: ignore
        except ImportError:
            self.skipTest("pymupdf not installed")

        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "DL_Unit_2.pdf"
            doc = fitz.open()
            page = doc.new_page()
            page.insert_text((72, 72), "Gradient Descent\nw = w - lr * grad")
            doc.save(pdf_path)
            doc.close()

            res = extract_document(pdf_path, subject="Deep Learning")
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["unit"], "Unit 2")
            self.assertEqual(res["sections"][0]["label"], "Page 1")
            self.assertIn("Gradient Descent", res["sections"][0]["text"])

    def test_unsupported_file_type_and_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "archive.zip"
            bad.write_bytes(b"PK\x03\x04")
            res = extract_document(bad, subject="ML")
            self.assertEqual(res["status"], "unsupported")
            self.assertIn("Unsupported file type", res["error"])

            missing = extract_document(Path(tmp) / "does_not_exist.pptx", subject="ML")
            self.assertEqual(missing["status"], "error")


if __name__ == "__main__":
    unittest.main()
