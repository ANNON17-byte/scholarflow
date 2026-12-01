"""Tests for flashcard creation, review tracking, and wrong-card filtering."""

from __future__ import annotations

import tempfile
import unittest

from tests.test_helpers import SKILL_ROOT  # noqa: F401
from scripts.flashcard_manager import add_flashcard, list_flashcards, record_review


class TestFlashcards(unittest.TestCase):
    def test_flashcard_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            c1 = add_flashcard(
                "ML", "Unit 3", "Entropy", "What is Entropy?",
                "Measure of impurity in a dataset.", "ML Unit 3 — Slide 4",
                card_type="definition", data_dir=data_dir,
            )["added"]
            c2 = add_flashcard(
                "ML", "Unit 3", "MSE", "Formula for MSE?",
                "1/n sum((y - y_hat)^2)", "ML Unit 3 — Slide 9",
                card_type="formula", data_dir=data_dir,
            )["added"]

            record_review(c1["id"], correct=False, data_dir=data_dir)
            record_review(c2["id"], correct=True, data_dir=data_dir)

            wrong = list_flashcards(subject="ML", wrong_only=True, data_dir=data_dir)
            self.assertEqual(wrong["count"], 1)
            self.assertEqual(wrong["cards"][0]["id"], c1["id"])


if __name__ == "__main__":
    unittest.main()
