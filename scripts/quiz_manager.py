"""Quiz history, adaptive difficulty recommendation, and weak-topic analytics."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from scripts.progress_manager import update_topic
from scripts.storage import read_json, utc_now_iso, write_json

QUIZ_FILE = "quiz_history.json"


def _default_quizzes() -> dict[str, Any]:
    return {"schema_version": 1, "attempts": []}


def record_attempt(
    subject: str,
    unit: str,
    topic: str,
    question_type: str,
    difficulty: int,
    correct: bool,
    score_pct: float | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Record a single quiz/viva question attempt and update topic progress."""
    if difficulty < 1 or difficulty > 4:
        raise ValueError("Difficulty must be between 1 (BASIC) and 4 (EXAM LEVEL).")

    data, warning = read_json(QUIZ_FILE, _default_quizzes, data_dir=data_dir)
    pct = score_pct if score_pct is not None else (100.0 if correct else 0.0)
    attempt = {
        "timestamp": utc_now_iso(),
        "subject": subject.strip(),
        "unit": unit.strip(),
        "topic": topic.strip(),
        "question_type": question_type.strip(),
        "difficulty": difficulty,
        "correct": bool(correct),
        "score_pct": round(float(pct), 2),
    }
    data.setdefault("attempts", []).append(attempt)
    write_json(QUIZ_FILE, data, data_dir=data_dir)

    # Sync with progress_manager
    new_status = "LEARNED" if pct >= 80.0 else ("NEEDS_REVISION" if pct < 50.0 else "LEARNING")
    new_conf = "High" if pct >= 80.0 else ("Medium" if pct >= 50.0 else "Low")
    update_topic(
        subject=subject,
        unit=unit,
        topic=topic,
        status=new_status,
        confidence=new_conf,
        quiz_score=pct,
        mistake_delta=(0 if correct else 1),
        data_dir=data_dir,
    )

    next_diff = recommend_difficulty(subject=subject, topic=topic, data_dir=data_dir)
    out: dict[str, Any] = {"recorded": attempt, "recommended_next_difficulty": next_diff}
    if warning:
        out["warning"] = warning
    return out


def recommend_difficulty(
    subject: str,
    topic: str | None = None,
    data_dir: str | Path | None = None,
) -> int:
    """Compute adaptive difficulty (1..4) from recent attempts."""
    data, _ = read_json(QUIZ_FILE, _default_quizzes, data_dir=data_dir)
    attempts = [
        a for a in data.get("attempts", [])
        if a["subject"].lower() == subject.lower()
        and (topic is None or a["topic"].lower() == topic.lower())
    ]
    if not attempts:
        return 1

    recent = attempts[-3:]
    last = recent[-1]
    if not last["correct"]:
        return max(1, int(last["difficulty"]) - 1)
    if len(recent) >= 2 and all(a["correct"] for a in recent[-2:]):
        return min(4, int(last["difficulty"]) + 1)
    return int(last["difficulty"])


def analyze_performance(
    subject: str,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Classify topics into STRONG, NEEDS_REVISION, and WEAK strictly from quiz data."""
    data, _ = read_json(QUIZ_FILE, _default_quizzes, data_dir=data_dir)
    attempts = [a for a in data.get("attempts", []) if a["subject"].lower() == subject.lower()]
    if not attempts:
        return {
            "subject": subject,
            "total_attempts": 0,
            "strong": [],
            "needs_revision": [],
            "weak": [],
            "message": "No quiz attempts recorded yet for this subject.",
        }

    by_topic: dict[str, list[float]] = defaultdict(list)
    for a in attempts:
        by_topic[a["topic"]].append(float(a["score_pct"]))

    strong: list[dict[str, Any]] = []
    needs_rev: list[dict[str, Any]] = []
    weak: list[dict[str, Any]] = []

    for t_name, scores in sorted(by_topic.items()):
        avg = round(sum(scores) / len(scores), 2)
        item = {"topic": t_name, "avg_score": avg, "attempts": len(scores)}
        if avg >= 80.0:
            strong.append(item)
        elif avg >= 50.0:
            needs_rev.append(item)
        else:
            weak.append(item)

    return {
        "subject": subject,
        "total_attempts": len(attempts),
        "strong": strong,
        "needs_revision": needs_rev,
        "weak": weak,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage quiz history and adaptive difficulty.")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    rec = sub.add_parser("record", help="Record a quiz attempt.")
    rec.add_argument("--subject", required=True)
    rec.add_argument("--unit", required=True)
    rec.add_argument("--topic", required=True)
    rec.add_argument("--type", default="short_answer")
    rec.add_argument("--difficulty", type=int, default=1)
    rec.add_argument("--correct", action="store_true")
    rec.add_argument("--score", type=float, default=None)

    perf = sub.add_parser("performance", help="Analyze strong/weak topics.")
    perf.add_argument("--subject", required=True)

    diff = sub.add_parser("difficulty", help="Get recommended next difficulty.")
    diff.add_argument("--subject", required=True)
    diff.add_argument("--topic", default=None)

    args = parser.parse_args()
    if args.command == "record":
        res = record_attempt(
            args.subject,
            args.unit,
            args.topic,
            args.type,
            args.difficulty,
            args.correct,
            score_pct=args.score,
            data_dir=args.data_dir,
        )
    elif args.command == "performance":
        res = analyze_performance(args.subject, data_dir=args.data_dir)
    else:
        res = {"recommended_difficulty": recommend_difficulty(args.subject, topic=args.topic, data_dir=args.data_dir)}
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
