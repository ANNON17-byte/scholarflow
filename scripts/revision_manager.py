"""Simple, transparent spaced-repetition revision scheduler."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from scripts.progress_manager import list_progress
from scripts.storage import read_json, utc_now_iso, write_json

REVISION_FILE = "revision_schedule.json"


def _default_schedule() -> dict[str, Any]:
    return {"schema_version": 1, "items": {}}


def _interval_days(status: str, confidence: str, mistakes: int) -> int:
    if status == "NEEDS_REVISION" or confidence == "Low" or mistakes >= 2:
        return 1
    if status == "LEARNING" or confidence == "Medium":
        return 2
    if status == "LEARNED" and confidence == "High":
        return 5
    if status == "MASTERED":
        return 14
    return 1


def schedule_topic(
    subject: str,
    unit: str,
    topic: str,
    status: str = "LEARNING",
    confidence: str = "Medium",
    mistakes: int = 0,
    reference_now: datetime | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Schedule or update a topic's next revision date."""
    now = reference_now or datetime.now(timezone.utc)
    days = _interval_days(status.upper(), confidence.capitalize(), mistakes)
    due_at = (now + timedelta(days=days)).isoformat()

    data, warning = read_json(REVISION_FILE, _default_schedule, data_dir=data_dir)
    key = f"{subject.strip().lower()}::{unit.strip().lower()}::{topic.strip().lower()}"
    item = {
        "subject": subject.strip(),
        "unit": unit.strip(),
        "topic": topic.strip(),
        "status": status.upper(),
        "confidence": confidence.capitalize(),
        "mistakes": mistakes,
        "interval_days": days,
        "last_scheduled": now.isoformat(),
        "due_at": due_at,
    }
    data.setdefault("items", {})[key] = item
    write_json(REVISION_FILE, data, data_dir=data_dir)
    out: dict[str, Any] = {"scheduled": item}
    if warning:
        out["warning"] = warning
    return out


def get_due_revisions(
    subject: str | None = None,
    as_of: datetime | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Return overdue and due-today revision items prioritized by urgency."""
    now = as_of or datetime.now(timezone.utc)
    data, _ = read_json(REVISION_FILE, _default_schedule, data_dir=data_dir)
    items = list(data.get("items", {}).values())

    # Also include NEEDS_REVISION topics from progress.json not yet scheduled
    progress_topics = list_progress(subject=subject, data_dir=data_dir).get("topics", [])
    scheduled_keys = {
        f"{i['subject'].lower()}::{i['unit'].lower()}::{i['topic'].lower()}" for i in items
    }
    for pt in progress_topics:
        k = f"{pt['subject'].lower()}::{pt['unit'].lower()}::{pt['topic'].lower()}"
        if k not in scheduled_keys and pt["status"] in {"NEEDS_REVISION", "LEARNING"}:
            items.append({
                "subject": pt["subject"],
                "unit": pt["unit"],
                "topic": pt["topic"],
                "status": pt["status"],
                "confidence": pt.get("confidence", "Low"),
                "mistakes": pt.get("mistakes", 0),
                "interval_days": 1,
                "due_at": utc_now_iso(),
            })

    due: list[dict[str, Any]] = []
    for item in items:
        if subject and item["subject"].lower() != subject.lower():
            continue
        due_dt = datetime.fromisoformat(item["due_at"])
        if due_dt.tzinfo is None:
            due_dt = due_dt.replace(tzinfo=timezone.utc)
        if due_dt <= now:
            due.append(item)

    def urgency(i: dict[str, Any]) -> tuple[int, int, int]:
        needs_rev = 1 if i.get("status") == "NEEDS_REVISION" else 0
        low_conf = 1 if i.get("confidence") == "Low" else 0
        mistakes = int(i.get("mistakes", 0))
        return (needs_rev, low_conf, mistakes)

    due.sort(key=urgency, reverse=True)
    return {"due_count": len(due), "due_items": due}


def main() -> None:
    parser = argparse.ArgumentParser(description="Spaced repetition revision scheduler.")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    sch = sub.add_parser("schedule", help="Schedule a topic for revision.")
    sch.add_argument("--subject", required=True)
    sch.add_argument("--unit", required=True)
    sch.add_argument("--topic", required=True)
    sch.add_argument("--status", default="LEARNING")
    sch.add_argument("--confidence", default="Medium")
    sch.add_argument("--mistakes", type=int, default=0)

    due = sub.add_parser("due", help="Show topics due for revision today.")
    due.add_argument("--subject", default=None)

    args = parser.parse_args()
    if args.command == "schedule":
        res = schedule_topic(
            args.subject, args.unit, args.topic,
            status=args.status, confidence=args.confidence,
            mistakes=args.mistakes, data_dir=args.data_dir,
        )
    else:
        res = get_due_revisions(subject=args.subject, data_dir=args.data_dir)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
