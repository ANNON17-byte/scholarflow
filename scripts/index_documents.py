"""Local document indexer with mtime/size caching and subject/unit organization."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.extract_documents import SUPPORTED_EXTS, extract_document
from scripts.storage import read_json, utc_now_iso, write_json

INDEX_FILE = "library_index.json"
SUBJECTS_FILE = "subjects.json"


def _default_index() -> dict[str, Any]:
    return {"schema_version": 1, "updated_at": utc_now_iso(), "documents": {}}


def _default_subjects() -> dict[str, Any]:
    return {"schema_version": 1, "active_subject": None, "subjects": {}}


def load_index(data_dir: str | Path | None = None) -> tuple[dict[str, Any], str | None]:
    return read_json(INDEX_FILE, _default_index, data_dir=data_dir)


def _sync_subjects(index_data: dict[str, Any], data_dir: str | Path | None = None) -> None:
    subj_data, _ = read_json(SUBJECTS_FILE, _default_subjects, data_dir=data_dir)
    subjects: dict[str, dict[str, Any]] = {}
    for doc in index_data.get("documents", {}).values():
        subj = doc.get("subject", "General")
        unit = doc.get("unit", "Unspecified Unit")
        entry = subjects.setdefault(subj, {"units": [], "document_count": 0})
        if unit not in entry["units"]:
            entry["units"].append(unit)
        entry["document_count"] += 1

    for entry in subjects.values():
        entry["units"].sort()

    subj_data["subjects"] = subjects
    if subj_data.get("active_subject") not in subjects:
        subj_data["active_subject"] = next(iter(subjects), None)
    write_json(SUBJECTS_FILE, subj_data, data_dir=data_dir)


def index_path(
    target_path: str | Path,
    subject: str = "General",
    unit: str | None = None,
    tier: str = "primary",
    force: bool = False,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Index a file or directory of supported documents with mtime/size caching."""
    target = Path(target_path).resolve()
    if not target.exists():
        return {"status": "error", "error": f"Path not found: {target}"}

    index_data, warning = load_index(data_dir=data_dir)
    docs = index_data.setdefault("documents", {})

    files = [target] if target.is_file() else sorted(
        p for p in target.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS
    )

    added = 0
    updated = 0
    skipped_cached = 0
    errors: list[dict[str, Any]] = []

    for file_path in files:
        key = str(file_path)
        stat = file_path.stat()
        existing = docs.get(key)
        if (
            not force
            and existing is not None
            and existing.get("mtime") == stat.st_mtime
            and existing.get("size") == stat.st_size
            and existing.get("subject") == subject
            and (unit is None or existing.get("unit") == unit)
            and existing.get("tier") == tier
        ):
            skipped_cached += 1
            continue

        extracted = extract_document(file_path, subject=subject, unit=unit, tier=tier)
        if extracted.get("status") != "ok":
            errors.append({"file": key, "error": extracted.get("error", "Unknown error")})
            continue

        if existing is None:
            added += 1
        else:
            updated += 1
        docs[key] = extracted

    index_data["updated_at"] = utc_now_iso()
    write_json(INDEX_FILE, index_data, data_dir=data_dir)
    _sync_subjects(index_data, data_dir=data_dir)

    res: dict[str, Any] = {
        "status": "ok",
        "added": added,
        "updated": updated,
        "skipped_cached": skipped_cached,
        "total_indexed_documents": len(docs),
        "errors": errors,
    }
    if warning:
        res["warning"] = warning
    return res


def list_library(
    subject: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """List indexed subjects, units, and documents."""
    index_data, warning = load_index(data_dir=data_dir)
    docs = index_data.get("documents", {})
    library: dict[str, dict[str, list[dict[str, Any]]]] = {}

    for doc in docs.values():
        doc_subj = doc.get("subject", "General")
        if subject and doc_subj.lower() != subject.lower():
            continue
        doc_unit = doc.get("unit", "Unspecified Unit")
        library.setdefault(doc_subj, {}).setdefault(doc_unit, []).append({
            "file_name": doc.get("file_name"),
            "file_type": doc.get("file_type"),
            "tier": doc.get("tier"),
            "section_count": doc.get("section_count", len(doc.get("sections", []))),
            "lecturer": doc.get("lecturer"),
            "file_path": doc.get("file_path"),
        })

    out: dict[str, Any] = {"subjects": library, "document_count": sum(
        len(u_docs) for units in library.values() for u_docs in units.values()
    )}
    if warning:
        out["warning"] = warning
    return out


def remove_from_index(
    subject: str | None = None,
    file_name: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Remove matching documents from the index."""
    index_data, _ = load_index(data_dir=data_dir)
    docs = index_data.get("documents", {})
    to_delete = []
    for key, doc in docs.items():
        subj_match = subject is None or doc.get("subject", "").lower() == subject.lower()
        name_match = file_name is None or doc.get("file_name", "").lower() == file_name.lower()
        if subj_match and name_match:
            to_delete.append(key)

    for key in to_delete:
        del docs[key]

    index_data["updated_at"] = utc_now_iso()
    write_json(INDEX_FILE, index_data, data_dir=data_dir)
    _sync_subjects(index_data, data_dir=data_dir)
    return {"removed": len(to_delete), "remaining": len(docs)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Index and list local study materials.")
    parser.add_argument("--data-dir", help="Optional custom data directory.")
    sub = parser.add_subparsers(dest="command", required=True)

    idx = sub.add_parser("index", help="Index a file or folder.")
    idx.add_argument("path", help="File or directory path.")
    idx.add_argument("--subject", default="General", help="Subject name.")
    idx.add_argument("--unit", default=None, help="Unit label.")
    idx.add_argument("--tier", choices=["primary", "exam"], default="primary")
    idx.add_argument("--force", action="store_true", help="Re-extract even if unchanged.")

    lst = sub.add_parser("list", help="List indexed library.")
    lst.add_argument("--subject", default=None, help="Filter by subject.")

    rm = sub.add_parser("remove", help="Remove documents from index.")
    rm.add_argument("--subject", default=None)
    rm.add_argument("--file-name", default=None)

    args = parser.parse_args()
    if args.command == "index":
        res = index_path(
            args.path,
            subject=args.subject,
            unit=args.unit,
            tier=args.tier,
            force=args.force,
            data_dir=args.data_dir,
        )
    elif args.command == "list":
        res = list_library(subject=args.subject, data_dir=args.data_dir)
    else:
        res = remove_from_index(subject=args.subject, file_name=args.file_name, data_dir=args.data_dir)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
