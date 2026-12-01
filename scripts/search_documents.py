"""Local document search with strict subject/unit isolation and V3 semantic extension point."""

from __future__ import annotations

import argparse
import json
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from scripts.index_documents import load_index


class SemanticSearchBackend(ABC):
    """Extension point for Version 3 local embeddings / vector search."""

    @abstractmethod
    def search(self, query: str, documents: list[dict[str, Any]], top_k: int = 8) -> list[dict[str, Any]]:
        """Return ranked search hits from local embeddings."""


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _simple_stem(token: str) -> str:
    for suffix in ("ings", "ing", "ies", "es", "ed", "s"):
        if len(token) > len(suffix) + 2 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def _score_section(query: str, query_tokens: list[str], title: str, text: str) -> float:
    if not query_tokens:
        return 0.0
    combined = f"{title}\n{text}"
    lower_combined = combined.lower()
    lower_title = title.lower()
    score = 0.0

    # Exact phrase boost
    if query.strip().lower() in lower_combined:
        score += 5.0
    if query.strip().lower() in lower_title:
        score += 4.0

    doc_tokens = set(_tokenize(combined))
    doc_stems = {_simple_stem(t) for t in doc_tokens}
    title_tokens = set(_tokenize(lower_title))

    matched = 0
    for qt in query_tokens:
        qs = _simple_stem(qt)
        if qt in title_tokens:
            score += 2.5
            matched += 1
        elif qt in doc_tokens:
            score += 1.5
            matched += 1
        elif qs in doc_stems:
            score += 1.0
            matched += 1

    if matched == 0:
        return 0.0
    coverage_ratio = matched / len(query_tokens)
    return round(score * (0.5 + 0.5 * coverage_ratio), 3)


def _classify_coverage(hits: list[dict[str, Any]], query_tokens: list[str]) -> str:
    if not hits:
        return "NOT FOUND"
    top_score = hits[0]["score"]
    if top_score >= max(4.0, len(query_tokens) * 1.8):
        return "HIGH"
    if top_score >= 2.0:
        return "MEDIUM"
    return "LOW"


def search_documents(
    query: str,
    subject: str | None = None,
    unit: str | None = None,
    tier: str | None = None,
    cross_subject: bool = False,
    top_k: int = 8,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Search indexed documents with strict subject and unit filtering."""
    index_data, warning = load_index(data_dir=data_dir)
    docs = index_data.get("documents", {})

    if not docs:
        return {
            "query": query,
            "coverage": "NOT FOUND",
            "hits": [],
            "message": "No documents are indexed yet.",
        }

    # Enforce subject isolation unless cross_subject is explicitly True
    if not cross_subject and subject is None:
        available_subjects = sorted({d.get("subject", "General") for d in docs.values()})
        if len(available_subjects) > 1:
            return {
                "query": query,
                "coverage": "AMBIGUOUS_SUBJECT",
                "hits": [],
                "available_subjects": available_subjects,
                "message": "Multiple subjects exist. Specify --subject or --cross-subject.",
            }

    query_tokens = [t for t in _tokenize(query) if len(t) > 1]
    hits: list[dict[str, Any]] = []

    for doc in docs.values():
        if not cross_subject and subject and doc.get("subject", "").lower() != subject.lower():
            continue
        if unit and doc.get("unit", "").lower() != unit.lower():
            continue
        if tier and doc.get("tier", "primary").lower() != tier.lower():
            continue

        for sec in doc.get("sections", []):
            title = sec.get("title", "")
            text = sec.get("text", "")
            score = _score_section(query, query_tokens, title, text)
            if score > 0:
                snippet = text[:400].strip()
                if len(text) > 400:
                    snippet += "..."
                hits.append({
                    "score": score,
                    "subject": doc.get("subject"),
                    "unit": doc.get("unit"),
                    "tier": doc.get("tier"),
                    "document": doc.get("file_name"),
                    "location": sec.get("label"),
                    "number": sec.get("number"),
                    "topic": title,
                    "snippet": snippet,
                })

    hits.sort(key=lambda h: h["score"], reverse=True)
    top_hits = hits[:top_k]
    coverage = _classify_coverage(top_hits, query_tokens)

    res: dict[str, Any] = {
        "query": query,
        "subject": subject or ("ALL (cross-subject)" if cross_subject else "AUTO"),
        "unit": unit,
        "coverage": coverage,
        "total_matches": len(hits),
        "hits": top_hits,
    }
    if warning:
        res["warning"] = warning
    return res


def main() -> None:
    parser = argparse.ArgumentParser(description="Search indexed study materials.")
    parser.add_argument("query", help="Search query or topic.")
    parser.add_argument("--subject", default=None, help="Filter by subject.")
    parser.add_argument("--unit", default=None, help="Filter by unit.")
    parser.add_argument("--tier", choices=["primary", "exam"], default=None)
    parser.add_argument("--cross-subject", action="store_true", help="Allow searching across all subjects.")
    parser.add_argument("--top-k", type=int, default=8)
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args()

    res = search_documents(
        args.query,
        subject=args.subject,
        unit=args.unit,
        tier=args.tier,
        cross_subject=args.cross_subject,
        top_k=args.top_k,
        data_dir=args.data_dir,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
