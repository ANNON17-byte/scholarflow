"""Extract traceable syllabus topic trees from indexed Tier 1 documents."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from scripts.index_documents import load_index

_IGNORE_TITLES = {
    "agenda", "outline", "thank you", "thanks", "questions", "q&a",
    "references", "bibliography", "table of contents", "contents",
}


def parse_syllabus(
    subject: str | None = None,
    unit: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Build a traceable unit -> topic map from indexed Tier 1 materials."""
    index_data, _ = load_index(data_dir=data_dir)
    docs = index_data.get("documents", {})
    syllabus: dict[str, dict[str, list[dict[str, Any]]]] = {}

    for doc in docs.values():
        if doc.get("tier", "primary") != "primary":
            continue
        doc_subj = doc.get("subject", "General")
        if subject and doc_subj.lower() != subject.lower():
            continue
        doc_unit = doc.get("unit", "Unspecified Unit")
        if unit and doc_unit.lower() != unit.lower():
            continue

        unit_topics = syllabus.setdefault(doc_subj, {}).setdefault(doc_unit, [])
        seen = {t["topic"].lower() for t in unit_topics}

        for sec in doc.get("sections", []):
            title = (sec.get("title") or "").strip()
            clean = re.sub(r"^\d+(\.\d+)*[\s).:-]+", "", title).strip()
            if not clean or len(clean) < 3 or clean.lower() in _IGNORE_TITLES:
                continue
            if clean.lower() not in seen:
                seen.add(clean.lower())
                unit_topics.append({
                    "topic": clean,
                    "source_document": doc.get("file_name"),
                    "source_location": sec.get("label"),
                })

    return {"syllabus": syllabus}


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse traceable syllabus from indexed materials.")
    parser.add_argument("--subject", default=None)
    parser.add_argument("--unit", default=None)
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args()
    print(json.dumps(parse_syllabus(subject=args.subject, unit=args.unit, data_dir=args.data_dir), indent=2))


if __name__ == "__main__":
    main()
