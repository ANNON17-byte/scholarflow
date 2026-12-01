"""Local JSON storage, validation, backup, export/import, and safe reset utilities."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SCHEMA_VERSION = 1

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = SKILL_ROOT / "data"


def get_data_dir(data_dir: str | Path | None = None) -> Path:
    """Resolve and ensure the local data directory exists."""
    if data_dir is not None:
        resolved = Path(data_dir)
    elif os.environ.get("SCHOLARFLOW_DATA_DIR"):
        resolved = Path(os.environ["SCHOLARFLOW_DATA_DIR"])
    else:
        resolved = DEFAULT_DATA_DIR
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def read_json(
    filename: str,
    default_factory: Callable[[], Any],
    data_dir: str | Path | None = None,
) -> tuple[Any, str | None]:
    """Read a JSON file safely, backing up and recovering if corrupted.

    Returns (data, warning_message).
    """
    target = get_data_dir(data_dir) / filename
    if not target.exists():
        return default_factory(), None

    raw = target.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        return default_factory(), f"{filename} was empty; initialized default structure."

    try:
        parsed = json.loads(raw)
        return parsed, None
    except json.JSONDecodeError as exc:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = target.with_name(f"{target.stem}.corrupt.{ts}.bak")
        try:
            backup_path.write_text(raw, encoding="utf-8")
        except OSError:
            pass
        warning = (
            f"Corrupted JSON in {filename} ({exc}). "
            f"Backed up to {backup_path.name} and re-initialized."
        )
        fresh = default_factory()
        write_json(filename, fresh, data_dir=data_dir)
        return fresh, warning


def write_json(
    filename: str,
    data: Any,
    data_dir: str | Path | None = None,
) -> Path:
    """Atomically write JSON data to the data directory."""
    d_dir = get_data_dir(data_dir)
    target = d_dir / filename
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.stem}_", suffix=".tmp", dir=str(d_dir))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    return target


def export_data(dest_zip: str | Path, data_dir: str | Path | None = None) -> dict[str, Any]:
    """Export all JSON files in the data directory to a zip archive."""
    d_dir = get_data_dir(data_dir)
    dest = Path(dest_zip)
    dest.parent.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for json_file in sorted(d_dir.glob("*.json")):
            zf.write(json_file, arcname=json_file.name)
            exported.append(json_file.name)
    return {"exported_files": exported, "archive": str(dest)}


def import_data(src_zip: str | Path, data_dir: str | Path | None = None) -> dict[str, Any]:
    """Safely import JSON files from a zip archive into the data directory."""
    d_dir = get_data_dir(data_dir)
    src = Path(src_zip)
    if not src.exists():
        raise FileNotFoundError(f"Archive not found: {src}")

    imported: list[str] = []
    skipped: list[str] = []
    with zipfile.ZipFile(src, "r") as zf:
        for member in zf.infolist():
            name = Path(member.filename).name
            # Prevent path traversal and only allow .json files
            if member.is_dir() or not name.endswith(".json") or name != member.filename:
                skipped.append(member.filename)
                continue
            raw = zf.read(member).decode("utf-8")
            parsed = json.loads(raw)  # Validate JSON before writing
            write_json(name, parsed, data_dir=d_dir)
            imported.append(name)
    return {"imported_files": imported, "skipped": skipped}


def reset_data(confirm: bool = False, data_dir: str | Path | None = None) -> dict[str, Any]:
    """Safely reset all local JSON data files only when confirm=True."""
    if not confirm:
        return {
            "reset": False,
            "message": "Reset aborted. Pass --confirm to permanently clear local study data.",
        }
    d_dir = get_data_dir(data_dir)
    removed: list[str] = []
    for json_file in sorted(d_dir.glob("*.json")):
        json_file.unlink()
        removed.append(json_file.name)
    return {"reset": True, "removed_files": removed}


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage local ScholarFlow storage.")
    parser.add_argument("--data-dir", help="Optional custom data directory.")
    sub = parser.add_subparsers(dest="command", required=True)

    exp = sub.add_parser("export", help="Export local JSON data to a zip file.")
    exp.add_argument("dest_zip", help="Destination zip path.")

    imp = sub.add_parser("import", help="Import local JSON data from a zip file.")
    imp.add_argument("src_zip", help="Source zip path.")

    rst = sub.add_parser("reset", help="Clear all local JSON data.")
    rst.add_argument("--confirm", action="store_true", help="Confirm deletion.")

    args = parser.parse_args()
    if args.command == "export":
        res = export_data(args.dest_zip, data_dir=args.data_dir)
    elif args.command == "import":
        res = import_data(args.src_zip, data_dir=args.data_dir)
    else:
        res = reset_data(confirm=args.confirm, data_dir=args.data_dir)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
