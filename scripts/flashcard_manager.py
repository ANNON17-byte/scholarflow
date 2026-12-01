"""Source-grounded flashcard storage, filtering, and review tracking."""

from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path
from typing import Any

from scripts.storage import read_json, utc_now_iso, write_json

FLASHCARDS_FILE = "flashcards.json"
VALID_CARD_TYPES = {"definition", "formula", "algorithm", "concept"}


def _default_flashcards() -> dict[str, Any]:
    return {"schema_version": 1, "cards": []}


def add_flashcard(
    subject: str,
    unit: str,
    topic: str,
    question: str,
    answer: str,
    source: str,
    card_type: str = "concept",
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Add a source-grounded flashcard."""
    if card_type not in VALID_CARD_TYPES:
        raise ValueError(f"Invalid card_type '{card_type}'. Valid: {sorted(VALID_CARD_TYPES)}")

    data, warning = read_json(FLASHCARDS_FILE, _default_flashcards, data_dir=data_dir)
    card = {
        "id": str(uuid.uuid4())[:8],
        "subject": subject.strip(),
        "unit": unit.strip(),
        "topic": topic.strip(),
        "card_type": card_type,
        "question": question.strip(),
        "answer": answer.strip(),
        "source": source.strip(),
        "times_reviewed": 0,
        "times_wrong": 0,
        "last_reviewed": None,
        "created_at": utc_now_iso(),
    }
    data.setdefault("cards", []).append(card)
    write_json(FLASHCARDS_FILE, data, data_dir=data_dir)
    out: dict[str, Any] = {"added": card}
    if warning:
        out["warning"] = warning
    return out


def record_review(
    card_id: str,
    correct: bool,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Record a flashcard review outcome."""
    data, _ = read_json(FLASHCARDS_FILE, _default_flashcards, data_dir=data_dir)
    for card in data.get("cards", []):
        if card["id"] == card_id:
            card["times_reviewed"] = int(card.get("times_reviewed", 0)) + 1
            if not correct:
                card["times_wrong"] = int(card.get("times_wrong", 0)) + 1
            card["last_reviewed"] = utc_now_iso()
            write_json(FLASHCARDS_FILE, data, data_dir=data_dir)
            return {"updated": card}
    return {"error": f"Flashcard '{card_id}' not found."}


def list_flashcards(
    subject: str | None = None,
    unit: str | None = None,
    wrong_only: bool = False,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """List flashcards with optional subject, unit, and wrong-only filters."""
    data, warning = read_json(FLASHCARDS_FILE, _default_flashcards, data_dir=data_dir)
    cards = data.get("cards", [])
    if subject:
        cards = [c for c in cards if c["subject"].lower() == subject.lower()]
    if unit:
        cards = [c for c in cards if c["unit"].lower() == unit.lower()]
    if wrong_only:
        cards = [c for c in cards if int(c.get("times_wrong", 0)) > 0]

    out: dict[str, Any] = {"count": len(cards), "cards": cards}
    if warning:
        out["warning"] = warning
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage source-grounded flashcards.")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    add_p = sub.add_parser("add", help="Add a flashcard.")
    add_p.add_argument("--subject", required=True)
    add_p.add_argument("--unit", required=True)
    add_p.add_argument("--topic", required=True)
    add_p.add_argument("--question", required=True)
    add_p.add_argument("--answer", required=True)
    add_p.add_argument("--source", required=True)
    add_p.add_argument("--type", default="concept", choices=sorted(VALID_CARD_TYPES))

    rev_p = sub.add_parser("review", help="Record a flashcard review.")
    rev_p.add_argument("card_id")
    rev_p.add_argument("--correct", action="store_true")

    lst_p = sub.add_parser("list", help="List flashcards.")
    lst_p.add_argument("--subject", default=None)
    lst_p.add_argument("--unit", default=None)
    lst_p.add_argument("--wrong-only", action="store_true")

    args = parser.parse_args()
    if args.command == "add":
        res = add_flashcard(
            args.subject, args.unit, args.topic, args.question,
            args.answer, args.source, card_type=args.type, data_dir=args.data_dir,
        )
    elif args.command == "review":
        res = record_review(args.card_id, correct=args.correct, data_dir=args.data_dir)
    else:
        res = list_flashcards(
            subject=args.subject, unit=args.unit, wrong_only=args.wrong_only, data_dir=args.data_dir,
        )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
