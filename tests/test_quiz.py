"""Tests for adaptive quiz engine, weak-topic detection, and mistake notebook."""

from __future__ import annotations

import tempfile
import unittest

from tests.test_helpers import SKILL_ROOT  # noqa: F401
from scripts.mistake_manager import add_mistake, clear_mistakes, list_mistakes
from scripts.quiz_manager import analyze_performance, recommend_difficulty, record_attempt


class TestQuizAndMistakes(unittest.TestCase):
    def test_adaptive_difficulty_and_performance(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            record_attempt("DL", "Unit 2", "Activation", "mcq", 1, True, 100.0, data_dir=data_dir)
            record_attempt("DL", "Unit 2", "Activation", "short_answer", 1, True, 90.0, data_dir=data_dir)
            self.assertEqual(recommend_difficulty("DL", "Activation", data_dir=data_dir), 2)

            record_attempt("DL", "Unit 3", "GRU", "short_answer", 2, False, 30.0, data_dir=data_dir)
            self.assertEqual(recommend_difficulty("DL", "GRU", data_dir=data_dir), 1)

            perf = analyze_performance("DL", data_dir=data_dir)
            self.assertEqual([x["topic"] for x in perf["strong"]], ["Activation"])
            self.assertEqual([x["topic"] for x in perf["weak"]], ["GRU"])

    def test_mistake_notebook(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            add_mistake(
                "DL", "GRU", "How many gates does GRU have?", "3 gates",
                "2 gates (update and reset)", "DL Unit 3 — Slide 12",
                category="Conceptual misunderstanding", data_dir=data_dir,
            )
            listed = list_mistakes(subject="DL", data_dir=data_dir)
            self.assertEqual(listed["count"], 1)

            self.assertFalse(clear_mistakes("DL", confirm=False, data_dir=data_dir)["cleared"])
            self.assertTrue(clear_mistakes("DL", confirm=True, data_dir=data_dir)["cleared"])
            self.assertEqual(list_mistakes(subject="DL", data_dir=data_dir)["count"], 0)


if __name__ == "__main__":
    unittest.main()
