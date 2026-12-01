"""Daily study planner and Last-Night Exam Mode schedule generator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.past_paper_analyzer import DISCLAIMER, analyze_past_papers
from scripts.progress_manager import get_incomplete_topics, get_weakest_topics
from scripts.storage import read_json, utc_now_iso, write_json

PLANS_FILE = "study_plans.json"


def _default_plans() -> dict[str, Any]:
    return {"schema_version": 1, "plans": []}


def generate_last_night_plan(
    subject: str,
    available_hours: float,
    units: list[str] | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Generate a realistic time-boxed Last-Night Exam Mode plan."""
    if available_hours <= 0:
        raise ValueError("available_hours must be positive.")

    total_minutes = int(round(available_hours * 60))
    weak = get_weakest_topics(subject=subject, data_dir=data_dir)
    incomplete = get_incomplete_topics(subject=subject, data_dir=data_dir)
    past = analyze_past_papers(subject=subject, data_dir=data_dir)
    freq_topics = list(past.get("topic_frequency", {}).keys())

    # Build prioritized queue without duplicates
    queue: list[tuple[str, str]] = []
    seen: set[str] = set()

    for item in weak:
        t = item["topic"]
        if t.lower() not in seen:
            seen.add(t.lower())
            queue.append((t, "Weak / needs revision"))

    for item in incomplete:
        t = item["topic"]
        if t.lower() not in seen:
            seen.add(t.lower())
            queue.append((t, "Unstudied / incomplete"))

    for t in freq_topics:
        if t.lower() not in seen:
            seen.add(t.lower())
            queue.append((t, "Frequent in supplied past papers"))

    if not queue and units:
        for u in units:
            queue.append((u, "Unit revision"))
    elif not queue:
        queue.append((f"{subject} Core Concepts & Formulas", "General revision"))

    # Reserve 15% (at least 10 min if total >= 60) for final quick quiz
    quiz_minutes = max(10, int(total_minutes * 0.15)) if total_minutes >= 60 else max(5, int(total_minutes * 0.2))
    study_minutes = total_minutes - quiz_minutes

    # Cap blocks to realistic 25-45 min chunks
    max_blocks = max(1, min(len(queue), study_minutes // 20 or 1))
    selected = queue[:max_blocks]
    per_block = study_minutes // len(selected)

    blocks: list[dict[str, Any]] = []
    cursor = 0
    for topic, reason in selected:
        start_str = f"{cursor // 60}:{cursor % 60:02d}"
        cursor += per_block
        end_str = f"{cursor // 60}:{cursor % 60:02d}"
        blocks.append({
            "time": f"{start_str}-{end_str}",
            "activity": f"Revise: {topic}",
            "priority_reason": reason,
        })

    # Final quick quiz block
    blocks.append({
        "time": f"{cursor // 60}:{cursor % 60:02d}-{total_minutes // 60}:{total_minutes % 60:02d}",
        "activity": "Quick active-recall quiz & formula check",
        "priority_reason": "Active recall consolidation",
    })

    plan = {
        "mode": "LAST_NIGHT",
        "subject": subject,
        "available_hours": available_hours,
        "created_at": utc_now_iso(),
        "schedule": blocks,
        "note": DISCLAIMER if freq_topics else "Prioritized using your tracked progress.",
    }
    data, _ = read_json(PLANS_FILE, _default_plans, data_dir=data_dir)
    data.setdefault("plans", []).append(plan)
    write_json(PLANS_FILE, data, data_dir=data_dir)
    return plan


def generate_daily_plan(
    subject: str,
    days_until_exam: int,
    hours_per_day: float,
    units: list[str] | None = None,
    break_minutes_per_hour: int = 10,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Generate a realistic multi-day study plan with breaks and active recall."""
    if days_until_exam < 1 or hours_per_day <= 0:
        raise ValueError("days_until_exam >= 1 and hours_per_day > 0 are required.")

    unit_list = units or [f"Unit {i}" for i in range(1, min(days_until_exam, 5) + 1)]
    weak = [w["topic"] for w in get_weakest_topics(subject=subject, data_dir=data_dir)]
    effective_minutes = int(hours_per_day * (60 - break_minutes_per_hour))

    days: list[dict[str, Any]] = []
    for day_idx in range(1, days_until_exam + 1):
        if day_idx == days_until_exam and days_until_exam > 1:
            focus = "Full-subject active recall, weak topics & formula sheet review"
        else:
            unit_name = unit_list[(day_idx - 1) % len(unit_list)]
            focus = f"{unit_name} concepts + active-recall quiz"
        days.append({
            "day": day_idx,
            "study_minutes": effective_minutes,
            "break_minutes": int(hours_per_day * break_minutes_per_hour),
            "focus": focus,
            "weak_topics_to_include": weak[:3],
        })

    plan = {
        "mode": "DAILY",
        "subject": subject,
        "days_until_exam": days_until_exam,
        "hours_per_day": hours_per_day,
        "created_at": utc_now_iso(),
        "days": days,
    }
    data, _ = read_json(PLANS_FILE, _default_plans, data_dir=data_dir)
    data.setdefault("plans", []).append(plan)
    write_json(PLANS_FILE, data, data_dir=data_dir)
    return plan


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate study and last-night exam plans.")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    ln = sub.add_parser("last-night", help="Generate Last-Night Exam Mode plan.")
    ln.add_argument("--subject", required=True)
    ln.add_argument("--hours", type=float, required=True)
    ln.add_argument("--units", nargs="*", default=None)

    dp = sub.add_parser("daily", help="Generate multi-day study plan.")
    dp.add_argument("--subject", required=True)
    dp.add_argument("--days", type=int, required=True)
    dp.add_argument("--hours-per-day", type=float, required=True)
    dp.add_argument("--units", nargs="*", default=None)

    args = parser.parse_args()
    if args.command == "last-night":
        res = generate_last_night_plan(args.subject, args.hours, units=args.units, data_dir=args.data_dir)
    else:
        res = generate_daily_plan(
            args.subject, args.days, args.hours_per_day, units=args.units, data_dir=args.data_dir,
        )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
