"""Analyze Tier 2 previous-year question papers and map questions to syllabus topics."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from scripts.index_documents import load_index
from scripts.syllabus_parser import parse_syllabus

DISCLAIMER = (
    "These topics appeared frequently in the supplied previous-year papers and may "
    "deserve additional revision. This does not guarantee they will appear in the upcoming exam."
)

_Q_START = re.compile(r"^(?:Q\.?\s*\d+[.):-]?|\d+[.)]|[a-z]\))\s+(.+)", re.IGNORECASE)
_MARKS_PAT = re.compile(r"[\[(]\s*(\d{1,2})\s*(?:marks?|m)\s*[\])]|(\d{1,2})\s+marks?\b", re.IGNORECASE)


def _detect_question_type(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("calculate", "compute", "find the value", "numerical", "solve")):
        return "numerical"
    if any(k in low for k in ("compare", "differentiate", "distinguish", "difference between")):
        return "comparison"
    if any(k in low for k in ("diagram", "architecture", "draw", "sketch")):
        return "diagram"
    if any(k in low for k in ("algorithm", "write steps", "pseudocode", "trace")):
        return "algorithm"
    if any(k in low for k in ("define", "what is", "list")):
        return "short_answer"
    return "long_answer"


def analyze_past_papers(
    subject: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Analyze indexed Tier 2 exam papers and compute topic/unit frequencies."""
    index_data, _ = load_index(data_dir=data_dir)
    docs = index_data.get("documents", {})
    syllabus_data = parse_syllabus(subject=subject, data_dir=data_dir).get("syllabus", {})

    # Flatten topics for matching
    known_topics: list[tuple[str, str]] = []  # (unit, topic)
    for subj_name, units in syllabus_data.items():
        if subject and subj_name.lower() != subject.lower():
            continue
        for u_name, t_list in units.items():
            for t in t_list:
                known_topics.append((u_name, t["topic"]))

    questions: list[dict[str, Any]] = []
    topic_counts: Counter[str] = Counter()
    unit_counts: Counter[str] = Counter()
    type_counts: Counter[str] = Counter()

    for doc in docs.values():
        if doc.get("tier") != "exam":
            continue
        if subject and doc.get("subject", "").lower() != subject.lower():
            continue

        for sec in doc.get("sections", []):
            for line in (sec.get("text") or "").splitlines():
                stripped = line.strip()
                m = _Q_START.match(stripped)
                if not m:
                    continue
                q_text = m.group(1).strip()
                marks_match = _MARKS_PAT.search(stripped)
                marks = int(marks_match.group(1) or marks_match.group(2)) if marks_match else None
                q_type = _detect_question_type(q_text)
                type_counts[q_type] += 1

                matched_topic = None
                matched_unit = doc.get("unit", "Unspecified Unit")
                q_low = q_text.lower()
                for u_name, t_name in known_topics:
                    if t_name.lower() in q_low or any(
                        w in q_low for w in t_name.lower().split() if len(w) > 3
                    ):
                        matched_topic = t_name
                        matched_unit = u_name
                        break

                if matched_topic:
                    topic_counts[matched_topic] += 1
                unit_counts[matched_unit] += 1

                questions.append({
                    "question": q_text,
                    "marks": marks,
                    "type": q_type,
                    "mapped_unit": matched_unit,
                    "mapped_topic": matched_topic,
                    "source": f"{doc.get('file_name')} — {sec.get('label')}",
                })

    return {
        "subject": subject or "ALL",
        "total_questions": len(questions),
        "topic_frequency": dict(topic_counts.most_common()),
        "unit_distribution": dict(unit_counts.most_common()),
        "question_type_distribution": dict(type_counts.most_common()),
        "questions": questions,
        "disclaimer": DISCLAIMER,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze past examination papers.")
    parser.add_argument("--subject", default=None)
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args()
    print(json.dumps(analyze_past_papers(subject=args.subject, data_dir=args.data_dir), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
