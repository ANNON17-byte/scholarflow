"""Topic coverage and study progress persistence manager."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.storage import read_json, utc_now_iso, write_json

PROGRESS_FILE = "progress.json"
VALID_STATUSES = {"NOT_STARTED", "LEARNING", "LEARNED", "NEEDS_REVISION", "MASTERED"}
VALID_CONFIDENCE = {"Low", "Medium", "High"}


def _default_progress() -> dict[str, Any]:
    return {"schema_version": 1, "topics": {}}


def _topic_key(subject: str, unit: str, topic: str) -> str:
    return f"{subject.strip().lower()}::{unit.strip().lower()}::{topic.strip().lower()}"


def update_topic(
    subject: str,
    unit: str,
    topic: str,
    status: str = "LEARNING",
    confidence: str | None = None,
    quiz_score: float | None = None,
    mistake_delta: int = 0,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Create or update a topic's study progress entry."""
    norm_status = status.strip().upper()
    if norm_status not in VALID_STATUSES:
        raise ValueError(f"Invalid status '{status}'. Must be one of {sorted(VALID_STATUSES)}.")

    if confidence is not None:
        norm_conf = confidence.strip().capitalize()
        if norm_conf not in VALID_CONFIDENCE:
            raise ValueError(f"Invalid confidence '{confidence}'. Must be Low, Medium, or High.")
    else:
        norm_conf = None

    data, warning = read_json(PROGRESS_FILE, _default_progress, data_dir=data_dir)
    topics = data.setdefault("topics", {})
    key = _topic_key(subject, unit, topic)
    now = utc_now_iso()

    entry = topics.get(key, {
        "subject": subject.strip(),
        "unit": unit.strip(),
        "topic": topic.strip(),
        "status": "NOT_STARTED",
        "confidence": "Low",
        "quiz_score": None,
        "last_studied": None,
        "attempts": 0,
        "mistakes": 0,
        "revision_history": [],
    })

    entry["status"] = norm_status
    if norm_conf is not None:
        entry["confidence"] = norm_conf
    if quiz_score is not None:
        entry["quiz_score"] = round(float(quiz_score), 2)
    entry["attempts"] = int(entry.get("attempts", 0)) + 1
    entry["mistakes"] = max(0, int(entry.get("mistakes", 0)) + mistake_delta)
    entry["last_studied"] = now
    entry.setdefault("revision_history", []).append({
        "timestamp": now,
        "status": norm_status,
        "quiz_score": entry["quiz_score"],
    })

    topics[key] = entry
    write_json(PROGRESS_FILE, data, data_dir=data_dir)
    out = {"entry": entry}
    if warning:
        out["warning"] = warning
    return out


def list_progress(
    subject: str | None = None,
    unit: str | None = None,
    status: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """List tracked topics with optional subject, unit, or status filters."""
    data, warning = read_json(PROGRESS_FILE, _default_progress, data_dir=data_dir)
    entries = list(data.get("topics", {}).values())
    if subject:
        entries = [e for e in entries if e["subject"].lower() == subject.lower()]
    if unit:
        entries = [e for e in entries if e["unit"].lower() == unit.lower()]
    if status:
        entries = [e for e in entries if e["status"].upper() == status.upper()]

    out: dict[str, Any] = {"count": len(entries), "topics": entries}
    if warning:
        out["warning"] = warning
    return out


def get_incomplete_topics(
    subject: str | None = None,
    data_dir: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Return topics not yet LEARNED or MASTERED."""
    all_entries = list_progress(subject=subject, data_dir=data_dir)["topics"]
    return [e for e in all_entries if e["status"] in {"NOT_STARTED", "LEARNING", "NEEDS_REVISION"}]


def get_weakest_topics(
    subject: str | None = None,
    limit: int = 10,
    data_dir: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Return weakest topics based strictly on tracked status, mistakes, and quiz scores."""
    all_entries = list_progress(subject=subject, data_dir=data_dir)["topics"]

    def weakness_rank(e: dict[str, Any]) -> tuple[int, int, float]:
        is_needs_rev = 1 if e["status"] == "NEEDS_REVISION" else 0
        mistakes = int(e.get("mistakes", 0))
        score = e.get("quiz_score")
        inv_score = -(score if score is not None else 100.0)
        return (is_needs_rev, mistakes, inv_score)

    weak = [
        e for e in all_entries
        if e["status"] == "NEEDS_REVISION"
        or int(e.get("mistakes", 0)) > 0
        or (e.get("quiz_score") is not None and e["quiz_score"] < 60.0)
        or e.get("confidence") == "Low"
    ]
    weak.sort(key=weakness_rank, reverse=True)
    return weak[:limit]


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage topic study progress.")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    upd = sub.add_parser("update", help="Update a topic status.")
    upd.add_argument("--subject", required=True)
    upd.add_argument("--unit", required=True)
    upd.add_argument("--topic", required=True)
    upd.add_argument("--status", required=True, choices=sorted(VALID_STATUSES))
    upd.add_argument("--confidence", default=None, choices=sorted(VALID_CONFIDENCE))
    upd.add_argument("--quiz-score", type=float, default=None)
    upd.add_argument("--mistake-delta", type=int, default=0)

    lst = sub.add_parser("list", help="List tracked topics.")
    lst.add_argument("--subject", default=None)
    lst.add_argument("--unit", default=None)
    lst.add_argument("--status", default=None)

    inc = sub.add_parser("incomplete", help="List incomplete topics.")
    inc.add_argument("--subject", default=None)

    wk = sub.add_parser("weakest", help="List weakest topics from tracked data.")
    wk.add_argument("--subject", default=None)
    wk.add_argument("--limit", type=int, default=10)

    args = parser.parse_args()
    if args.command == "update":
        res = update_topic(
            args.subject,
            args.unit,
            args.topic,
            status=args.status,
            confidence=args.confidence,
            quiz_score=args.quiz_score,
            mistake_delta=args.mistake_delta,
            data_dir=args.data_dir,
        )
    elif args.command == "list":
        res = list_progress(subject=args.subject, unit=args.unit, status=args.status, data_dir=args.data_dir)
    elif args.command == "incomplete":
        res = {"topics": get_incomplete_topics(subject=args.subject, data_dir=args.data_dir)}
    else:
        res = {"topics": get_weakest_topics(subject=args.subject, limit=args.limit, data_dir=args.data_dir)}
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
