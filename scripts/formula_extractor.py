"""Extract mathematical formulas and equations from indexed Tier 1 materials."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from scripts.index_documents import load_index

_FORMULA_PATTERN = re.compile(
    r"(?:^|\s)([A-Za-z_][A-Za-z0-9_(){}\[\],]*\s*=\s*[^=\n]{3,120})|"
    r"(\$\$?[^$\n]{3,120}\$\$?)|"
    r"(?:Formula\s*:\s*(.+))"
)
_MATH_HINT = re.compile(r"[=+\-*/^∑Σ∫√σλθμ]|\\frac|\\sum|\blog\b|\bsqrt\b", re.IGNORECASE)


def extract_formulas(
    subject: str | None = None,
    unit: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Extract candidate formulas strictly from indexed Tier 1 documents."""
    index_data, _ = load_index(data_dir=data_dir)
    docs = index_data.get("documents", {})
    formulas: list[dict[str, Any]] = []

    for doc in docs.values():
        if doc.get("tier", "primary") != "primary":
            continue
        if subject and doc.get("subject", "").lower() != subject.lower():
            continue
        if unit and doc.get("unit", "").lower() != unit.lower():
            continue

        for sec in doc.get("sections", []):
            lines = (sec.get("text") or "").splitlines()
            for idx, line in enumerate(lines):
                stripped = line.strip()
                if len(stripped) < 4 or len(stripped) > 160:
                    continue
                if "=" in stripped or "Formula:" in stripped or "$" in stripped:
                    if _MATH_HINT.search(stripped) and not stripped.lower().startswith("http"):
                        # Capture up to 2 following lines as potential symbol explanation
                        context_lines = [
                            lines[j].strip()
                            for j in range(idx + 1, min(idx + 3, len(lines)))
                            if lines[j].strip()
                        ]
                        formulas.append({
                            "subject": doc.get("subject"),
                            "unit": doc.get("unit"),
                            "topic": sec.get("title"),
                            "formula": stripped,
                            "context": context_lines,
                            "source": f"{doc.get('file_name')} — {sec.get('label')}",
                        })

    return {"count": len(formulas), "formulas": formulas}


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract source-grounded formulas.")
    parser.add_argument("--subject", default=None)
    parser.add_argument("--unit", default=None)
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args()
    print(json.dumps(extract_formulas(subject=args.subject, unit=args.unit, data_dir=args.data_dir), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
