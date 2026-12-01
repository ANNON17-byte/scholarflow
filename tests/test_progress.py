"""Tests for progress persistence, corrupted JSON recovery, export/import, and safe reset."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_helpers import SKILL_ROOT  # noqa: F401
from scripts.progress_manager import (
    get_incomplete_topics,
    get_weakest_topics,
    list_progress,
    update_topic,
)
from scripts.storage import export_data, import_data, reset_data


class TestProgressAndStorage(unittest.TestCase):
    def test_progress_lifecycle_and_weakest(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            update_topic("ML", "Unit 3", "ID3", status="LEARNED", confidence="High", quiz_score=90, data_dir=data_dir)
            update_topic("ML", "Unit 3", "CART", status="NOT_STARTED", confidence="Low", data_dir=data_dir)
            update_topic("ML", "Unit 4", "SVM", status="NEEDS_REVISION", confidence="Low", quiz_score=35, mistake_delta=2, data_dir=data_dir)

            all_ml = list_progress(subject="ML", data_dir=data_dir)
            self.assertEqual(all_ml["count"], 3)

            incomplete = get_incomplete_topics(subject="ML", data_dir=data_dir)
            self.assertEqual({t["topic"] for t in incomplete}, {"CART", "SVM"})

            weak = get_weakest_topics(subject="ML", data_dir=data_dir)
            self.assertEqual(weak[0]["topic"], "SVM")

    def test_corrupted_json_recovery_and_export_import_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            data_dir.mkdir()
            corrupt_file = data_dir / "progress.json"
            corrupt_file.write_text("{bad json!!!", encoding="utf-8")

            res = list_progress(data_dir=data_dir)
            self.assertEqual(res["count"], 0)
            self.assertIn("warning", res)
            backups = list(data_dir.glob("progress.corrupt.*.bak"))
            self.assertEqual(len(backups), 1)

            update_topic("DL", "Unit 1", "Perceptron", status="MASTERED", confidence="High", data_dir=data_dir)
            zip_path = Path(tmp) / "backup.zip"
            exp = export_data(zip_path, data_dir=data_dir)
            self.assertIn("progress.json", exp["exported_files"])

            # Reset without confirm must abort
            abort = reset_data(confirm=False, data_dir=data_dir)
            self.assertFalse(abort["reset"])

            # Reset with confirm clears files
            ok = reset_data(confirm=True, data_dir=data_dir)
            self.assertTrue(ok["reset"])
            self.assertEqual(list_progress(data_dir=data_dir)["count"], 0)

            # Import restores data
            imp = import_data(zip_path, data_dir=data_dir)
            self.assertIn("progress.json", imp["imported_files"])
            self.assertEqual(list_progress(data_dir=data_dir)["count"], 1)


if __name__ == "__main__":
    unittest.main()
