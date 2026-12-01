"""Tests for spaced-repetition revision scheduling and study planning."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from tests.test_helpers import SKILL_ROOT  # noqa: F401
from scripts.progress_manager import update_topic
from scripts.revision_manager import get_due_revisions, schedule_topic
from scripts.study_planner import generate_daily_plan, generate_last_night_plan


class TestRevisionAndPlanning(unittest.TestCase):
    def test_spaced_repetition_and_due_items(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            base_time = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
            schedule_topic(
                "ML", "Unit 3", "ID3", status="NEEDS_REVISION",
                confidence="Low", mistakes=2, reference_now=base_time, data_dir=data_dir,
            )
            schedule_topic(
                "ML", "Unit 1", "Linear Regression", status="MASTERED",
                confidence="High", mistakes=0, reference_now=base_time, data_dir=data_dir,
            )

            # After 2 days, ID3 (interval 1d) is due, Linear Regression (14d) is not
            check_time = base_time + timedelta(days=2)
            due = get_due_revisions(subject="ML", as_of=check_time, data_dir=data_dir)
            self.assertEqual(due["due_count"], 1)
            self.assertEqual(due["due_items"][0]["topic"], "ID3")

    def test_last_night_and_daily_plans(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            update_topic("DL", "Unit 3", "GRU", status="NEEDS_REVISION", confidence="Low", mistake_delta=2, data_dir=data_dir)
            ln = generate_last_night_plan("DL", available_hours=3.0, data_dir=data_dir)
            self.assertEqual(ln["mode"], "LAST_NIGHT")
            self.assertGreaterEqual(len(ln["schedule"]), 2)
            self.assertIn("GRU", ln["schedule"][0]["activity"])

            daily = generate_daily_plan("DL", days_until_exam=3, hours_per_day=2.5, data_dir=data_dir)
            self.assertEqual(len(daily["days"]), 3)


if __name__ == "__main__":
    unittest.main()
