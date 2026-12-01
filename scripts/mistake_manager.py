"""Mistake notebook manager for tracking and revising recurring student errors."""

from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path
from typing import Any

from scripts.storage import read_json, utc_now_iso, write_json

MISTAKES_FILE = "mistakes.json"
MISTAKE_CATEGORIES = {
    "Conceptual misunderstanding",
    "Missing definition",
    "Incorrect formula",
    "Incorrect algorithm step",
    "Confusion between concepts",
    "Incomplete answer",
    "Calculation error",
}


def _default_mistakes() -> dict[str, Any]:
    return {"schema_version": 1, "mistakes": []}


def add_mistake(
    subject: str,
    topic: str,
    question: str,
    student_answer: str,
    correct_answer: str,
    source: str,
    category: str = "Conceptual misunderstanding",
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Log a mistake into the local mistake notebook."""
    if category not in MISTAKE_CATEGORIES:
        raise ValueError(f"Invalid category '{category}'. Valid: {sorted(MISTAKE_CATEGORIES)}")

    data, warning = read_json(MISTAKES_FILE, _default_mistakes, data_dir=data_dir)
    entry = {
        "id": str(uuid.uuid4())[:8],
        "date": utc_now_iso(),
        "subject": subject.strip(),
        "topic": topic.strip(),
        "question": question.strip(),
        "student_answer": student_answer.strip(),
        "correct_answer": correct_answer.strip(),
        "source": source.strip(),
        "category": category,
        "resolved": False,
    }
    data.setdefault("mistakes", []).append(entry)
    write_json(MISTAKES_FILE, data, data_dir=data_dir)
    out: dict[str, Any] = {"added": entry}
    if warning:
        out["warning"] = warning
    return out


def list_mistakes(
    subject: str | None = None,
    topic: str | None = None,
    unresolved_only: bool = False,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Retrieve logged mistakes with optional filtering."""
    data, warning = read_json(MISTAKES_FILE, _default_mistakes, data_dir=data_dir)
    items = data.get("mistakes", [])
    if subject:
        items = [m for m in items if m["subject"].lower() == subject.lower()]
    if topic:
        items = [m for m in items if m["topic"].lower() == topic.lower()]
    if unresolved_only:
        items = [m for m in items if not m.get("resolved", False)]

    out: dict[str, Any] = {"count": len(items), "mistakes": items}
    if warning:
        out["warning"] = warning
    return out


def clear_mistakes(
    subject: str,
    confirm: bool = False,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Clear mistakes for a subject only when confirm=True."""
    if not confirm:
        return {"cleared": False, "message": "Pass --confirm to clear mistakes for this subject."}
    data, _ = read_json(MISTAKES_FILE, _default_mistakes, data_dir=data_dir)
    before = len(data.get("mistakes", []))
    data["mistakes"] = [m for m in data.get("mistakes", []) if m["subject"].lower() != subject.lower()]
    after = len(data["mistakes"])
    write_json(MISTAKES_FILE, data, data_dir=data_dir)
    return {"cleared": True, "removed_count": before - after}


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage student mistake notebook.")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    add_p = sub.add_parser("add", help="Log a mistake.")
    add_p.add_argument("--subject", required=True)
    add_p.add_argument("--topic", required=True)
    add_p.add_argument("--question", required=True)
    add_p.add_argument("--student-answer", required=True)
    add_p.add_argument("--correct-answer", required=True)
    add_p.add_argument("--source", required=True)
    add_p.add_argument("--category", default="Conceptual misunderstanding")

    lst_p = sub.add_parser("list", help="List mistakes.")
    lst_p.add_argument("--subject", default=None)
    lst_p.add_argument("--topic", default=None)
    lst_p.add_argument("--unresolved-only", action="store_true")

    clr_p = sub.add_parser("clear", help="Clear mistakes for a subject.")
    clr_p.add_argument("--subject", required=True)
    clr_p.add_argument("--confirm", action="store_true")

    args = parser.parse_args()
    if args.command == "add":
        res = add_mistake(
            args.subject, args.topic, args.question, args.student_answer,
            args.correct_answer, args.source, category=args.category, data_dir=args.data_dir,
        )
    elif args.command == "list":
        res = list_mistakes(
            subject=args.subject, topic=args.topic,
            unresolved_only=args.unresolved_only, data_dir=args.data_dir,
        )
    else:
        res = clear_mistakes(args.subject, confirm=args.confirm, data_dir=args.data_dir)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
