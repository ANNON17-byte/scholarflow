"""Tests for indexing, mtime caching, subject/unit isolation, and coverage classification."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_helpers import create_sample_pptx
from scripts.index_documents import index_path, list_library
from scripts.search_documents import search_documents


class TestSearchAndIndexing(unittest.TestCase):
    def test_empty_index_search(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            res = search_documents("ID3", subject="Machine Learning", data_dir=data_dir)
            self.assertEqual(res["coverage"], "NOT FOUND")
            self.assertEqual(res["hits"], [])

    def test_subject_and_unit_isolation_and_caching(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data_dir = tmp_path / "data"
            docs_dir = tmp_path / "docs"

            ml_pptx = create_sample_pptx(
                docs_dir / "ML_Unit_3.pptx",
                [("ID3 Decision Tree", ["ID3 uses Information Gain and Entropy to split nodes."], "")],
            )
            dl_pptx = create_sample_pptx(
                docs_dir / "DL_Unit_2.pptx",
                [("Activation Functions", ["ReLU and Sigmoid are activation functions in neural networks."], "")],
            )

            r1 = index_path(ml_pptx, subject="Machine Learning", unit="Unit 3", data_dir=data_dir)
            self.assertEqual(r1["added"], 1)
            # Second index without modification should hit cache
            r1_cached = index_path(ml_pptx, subject="Machine Learning", unit="Unit 3", data_dir=data_dir)
            self.assertEqual(r1_cached["skipped_cached"], 1)

            index_path(dl_pptx, subject="Deep Learning", unit="Unit 2", data_dir=data_dir)

            lib = list_library(data_dir=data_dir)
            self.assertEqual(lib["document_count"], 2)

            # Searching DL for ID3 must NOT leak ML content
            dl_search = search_documents("ID3", subject="Deep Learning", data_dir=data_dir)
            self.assertEqual(dl_search["coverage"], "NOT FOUND")
            self.assertEqual(dl_search["hits"], [])

            # Searching ML Unit 3 finds ID3 with HIGH coverage
            ml_search = search_documents("ID3", subject="Machine Learning", unit="Unit 3", data_dir=data_dir)
            self.assertEqual(ml_search["coverage"], "HIGH")
            self.assertEqual(ml_search["hits"][0]["location"], "Slide 1")

            # Searching ML Unit 1 (wrong unit) returns NOT FOUND
            wrong_unit = search_documents("ID3", subject="Machine Learning", unit="Unit 1", data_dir=data_dir)
            self.assertEqual(wrong_unit["coverage"], "NOT FOUND")

            # Cross-subject search finds it when explicitly requested
            cross = search_documents("ID3", cross_subject=True, data_dir=data_dir)
            self.assertGreaterEqual(cross["total_matches"], 1)


if __name__ == "__main__":
    unittest.main()
