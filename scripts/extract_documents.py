"""Document extraction for PPTX, PDF, DOCX, TXT, MD, and lecture images.

Uses Python standard library for PPTX (zip + XML), DOCX fallback, TXT, and MD,
and uses pymupdf/pypdf/python-docx when installed. Never executes code from
documents and treats all extracted text strictly as data.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

SUPPORTED_TEXT_EXTS = {".pptx", ".pdf", ".docx", ".txt", ".md"}
SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
SUPPORTED_EXTS = SUPPORTED_TEXT_EXTS | SUPPORTED_IMAGE_EXTS

_PPTX_NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
_DOCX_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def infer_unit_from_path(path: Path) -> str | None:
    """Infer unit label from filename or parent folder if explicitly present."""
    candidates = [path.stem, path.parent.name]
    for text in candidates:
        match = re.search(
            r"(?:^|[^a-z0-9])(unit|module|chapter|ch)[\s_-]*(\d+)(?:[^a-z0-9]|$)",
            text,
            re.IGNORECASE,
        )
        if match:
            label = match.group(1).capitalize()
            if label.lower() == "ch":
                label = "Chapter"
            return f"{label} {match.group(2)}"
    return None


def _extract_lecturer(text: str) -> str | None:
    """Extract lecturer/professor name only if explicitly labeled in text."""
    patterns = [
        r"(?:Lecturer|Instructor|Professor|Faculty|By)\s*:\s*([A-Z][A-Za-z. ]{2,50})",
        r"\b((?:Prof\.|Dr\.) +[A-Z][A-Za-z. ]{2,40})",
    ]
    for pat in patterns:
        match = re.search(pat, text)
        if match:
            return " ".join(match.group(1).strip().split())
    return None


def _extract_pptx_slide_order(zf: zipfile.ZipFile) -> list[str]:
    """Return ordered list of slide XML paths inside a PPTX archive."""
    all_slides = [
        name for name in zf.namelist()
        if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
    ]

    def slide_num(name: str) -> int:
        m = re.search(r"slide(\d+)\.xml$", name)
        return int(m.group(1)) if m else 0

    all_slides.sort(key=slide_num)

    # Prefer presentation.xml order when present
    if "ppt/presentation.xml" in zf.namelist() and "ppt/_rels/presentation.xml.rels" in zf.namelist():
        try:
            rels_root = ET.fromstring(zf.read("ppt/_rels/presentation.xml.rels"))
            rid_to_target: dict[str, str] = {}
            for rel in rels_root:
                rid = rel.attrib.get("Id")
                target = rel.attrib.get("Target", "")
                if rid and "slides/slide" in target:
                    norm = target.lstrip("/")
                    if not norm.startswith("ppt/"):
                        norm = f"ppt/{norm}"
                    rid_to_target[rid] = norm

            pres_root = ET.fromstring(zf.read("ppt/presentation.xml"))
            ordered: list[str] = []
            for sld_id in pres_root.findall(".//p:sldId", _PPTX_NS):
                rid = sld_id.attrib.get(f"{{{_PPTX_NS['r']}}}id")
                if rid and rid in rid_to_target and rid_to_target[rid] in all_slides:
                    ordered.append(rid_to_target[rid])
            if ordered:
                return ordered
        except ET.ParseError:
            pass
    return all_slides


def _extract_text_from_pptx_xml(xml_bytes: bytes) -> tuple[str | None, list[str]]:
    """Extract title (if any) and paragraph lines from a PPTX slide XML."""
    root = ET.fromstring(xml_bytes)
    title: str | None = None
    lines: list[str] = []

    for sp in root.findall(".//p:sp", _PPTX_NS):
        ph = sp.find(".//p:ph", _PPTX_NS)
        ph_type = ph.attrib.get("type", "") if ph is not None else ""
        sp_lines: list[str] = []
        for para in sp.findall(".//a:p", _PPTX_NS):
            runs = [t.text for t in para.findall(".//a:t", _PPTX_NS) if t.text]
            line = "".join(runs).strip()
            if line:
                sp_lines.append(line)
        if sp_lines:
            if ph_type in {"title", "ctrTitle"} and title is None:
                title = " ".join(sp_lines)
            lines.extend(sp_lines)

    # Also extract table cells if present
    for tbl in root.findall(".//a:tbl", _PPTX_NS):
        for row in tbl.findall(".//a:tr", _PPTX_NS):
            cells: list[str] = []
            for cell in row.findall(".//a:tc", _PPTX_NS):
                cell_text = " ".join(
                    t.text.strip() for t in cell.findall(".//a:t", _PPTX_NS) if t.text and t.text.strip()
                )
                if cell_text:
                    cells.append(cell_text)
            if cells:
                lines.append(" | ".join(cells))

    if title is None and lines:
        title = lines[0][:120]
    return title, lines


def _extract_pptx_notes(zf: zipfile.ZipFile, slide_path: str) -> str:
    """Extract speaker notes linked to a PPTX slide if present."""
    slide_name = Path(slide_path).name
    rels_path = f"ppt/slides/_rels/{slide_name}.rels"
    if rels_path not in zf.namelist():
        return ""
    try:
        rels_root = ET.fromstring(zf.read(rels_path))
        for rel in rels_root:
            target = rel.attrib.get("Target", "")
            if "notesSlide" in target:
                norm = target.replace("../", "ppt/").lstrip("/")
                if not norm.startswith("ppt/"):
                    norm = f"ppt/{norm}"
                if norm in zf.namelist():
                    notes_root = ET.fromstring(zf.read(norm))
                    texts = [
                        t.text.strip()
                        for t in notes_root.findall(".//a:t", _PPTX_NS)
                        if t.text and t.text.strip()
                    ]
                    return "\n".join(texts)
    except ET.ParseError:
        return ""
    return ""


def _extract_pptx_media_refs(zf: zipfile.ZipFile, slide_path: str) -> list[str]:
    """Return media/image paths referenced by a PPTX slide."""
    slide_name = Path(slide_path).name
    rels_path = f"ppt/slides/_rels/{slide_name}.rels"
    if rels_path not in zf.namelist():
        return []
    refs: list[str] = []
    try:
        rels_root = ET.fromstring(zf.read(rels_path))
        for rel in rels_root:
            rel_type = rel.attrib.get("Type", "")
            target = rel.attrib.get("Target", "")
            if "image" in rel_type.lower() or "/media/" in target.lower():
                norm = target.replace("../", "ppt/").lstrip("/")
                if not norm.startswith("ppt/"):
                    norm = f"ppt/{norm}"
                refs.append(norm)
    except ET.ParseError:
        return []
    return refs


def _detect_slide_diagram_metadata(
    xml_bytes: bytes,
    slide_num: int,
    label: str,
    title: str | None,
    lines: list[str],
    media_refs: list[str],
) -> list[dict[str, Any]]:
    """Detect diagram/visual regions in a PPTX slide without fabricating structure."""
    root = ET.fromstring(xml_bytes)
    has_pic = len(root.findall(".//p:pic", _PPTX_NS)) > 0 or len(media_refs) > 0
    has_connectors = len(root.findall(".//p:cxnSp", _PPTX_NS)) > 0
    joined = " ".join(lines).lower()
    has_diagram_keyword = any(
        kw in joined
        for kw in (
            "diagram", "architecture", "flowchart", "pipeline",
            "uml", "dfd", "er diagram", "block diagram", "fig.", "figure",
        )
    )
    if not (has_pic or has_connectors or has_diagram_keyword):
        return []

    confidence = "high" if (has_connectors and lines) else ("medium" if (has_pic or has_diagram_keyword) else "low")
    uncertainty = (
        "Visual layout extracted from slide shapes and text labels; inspect original slide image for exact geometry."
        if has_pic
        else "Detected from slide connectors/keywords and text labels."
    )
    return [{
        "diagram_id": f"slide_{slide_num}_fig_1",
        "location": label,
        "number": slide_num,
        "title": title or label,
        "media_refs": media_refs,
        "has_embedded_image": has_pic,
        "has_connectors": has_connectors,
        "detected_labels": [ln[:100] for ln in lines[:12]],
        "confidence": confidence,
        "uncertainty": uncertainty,
    }]


def extract_pptx(path: Path) -> list[dict[str, Any]]:
    """Extract slides, speaker notes, and diagram metadata from a PPTX file."""
    sections: list[dict[str, Any]] = []
    with zipfile.ZipFile(path, "r") as zf:
        slide_paths = _extract_pptx_slide_order(zf)
        for idx, slide_path in enumerate(slide_paths, start=1):
            xml_bytes = zf.read(slide_path)
            title, lines = _extract_text_from_pptx_xml(xml_bytes)
            notes = _extract_pptx_notes(zf, slide_path)
            media_refs = _extract_pptx_media_refs(zf, slide_path)
            diagrams = _detect_slide_diagram_metadata(
                xml_bytes, idx, f"Slide {idx}", title, lines, media_refs
            )
            content = "\n".join(lines)
            if notes:
                content = f"{content}\n[Speaker Notes]\n{notes}".strip()
            sections.append({
                "number": idx,
                "label": f"Slide {idx}",
                "title": title or f"Slide {idx}",
                "text": content,
                "diagrams": diagrams,
            })
    return sections


def extract_pdf(path: Path) -> list[dict[str, Any]]:
    """Extract pages from a PDF file using pymupdf or pypdf."""
    try:
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            import fitz  # type: ignore

        sections: list[dict[str, Any]] = []
        with fitz.open(path) as doc:
            for idx, page in enumerate(doc, start=1):
                text = (page.get_text("text") or "").strip()
                first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), None)
                images = page.get_images(full=True)
                diagrams: list[dict[str, Any]] = []
                if images or any(
                    kw in text.lower()
                    for kw in ("diagram", "architecture", "flowchart", "fig.", "figure")
                ):
                    diagrams.append({
                        "diagram_id": f"page_{idx}_fig_1",
                        "location": f"Page {idx}",
                        "number": idx,
                        "title": first_line[:120] if first_line else f"Page {idx}",
                        "image_count": len(images),
                        "has_embedded_image": len(images) > 0,
                        "detected_labels": [ln.strip()[:100] for ln in text.splitlines()[:10] if ln.strip()],
                        "confidence": "medium" if images else "low",
                        "uncertainty": "PDF image/text heuristic; inspect page visually for exact diagram edges.",
                    })
                sections.append({
                    "number": idx,
                    "label": f"Page {idx}",
                    "title": (first_line[:120] if first_line else f"Page {idx}"),
                    "text": text,
                    "diagrams": diagrams,
                })
        return sections
    except ImportError:
        pass

    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(path))
        sections = []
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), None)
            sections.append({
                "number": idx,
                "label": f"Page {idx}",
                "title": (first_line[:120] if first_line else f"Page {idx}"),
                "text": text,
            })
        return sections
    except ImportError as exc:
        raise RuntimeError(
            "PDF extraction requires 'pymupdf' or 'pypdf'. Install one with: pip install pymupdf"
        ) from exc


def extract_docx(path: Path) -> list[dict[str, Any]]:
    """Extract paragraphs/sections from a DOCX file."""
    paragraphs: list[str] = []
    used_python_docx = False
    try:
        import docx  # type: ignore

        doc = docx.Document(str(path))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    paragraphs.append(" | ".join(cells))
        used_python_docx = True
    except Exception:
        used_python_docx = False

    if not used_python_docx:
        with zipfile.ZipFile(path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                return []
            root = ET.fromstring(zf.read("word/document.xml"))
            for p in root.findall(".//w:p", _DOCX_NS):
                texts = [t.text for t in p.findall(".//w:t", _DOCX_NS) if t.text]
                line = "".join(texts).strip()
                if line:
                    paragraphs.append(line)

    full_text = "\n".join(paragraphs)
    title = paragraphs[0][:120] if paragraphs else path.stem
    return [{
        "number": 1,
        "label": "Document",
        "title": title,
        "text": full_text,
    }]


def extract_text_or_md(path: Path) -> list[dict[str, Any]]:
    """Extract sections from a TXT or Markdown file."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".md":
        lines = raw.splitlines()
        sections: list[dict[str, Any]] = []
        current_title = path.stem
        current_lines: list[str] = []
        sec_num = 1
        for line in lines:
            if re.match(r"^#{1,2}\s+", line):
                if current_lines:
                    sections.append({
                        "number": sec_num,
                        "label": f"Section {sec_num}",
                        "title": current_title,
                        "text": "\n".join(current_lines).strip(),
                    })
                    sec_num += 1
                current_title = re.sub(r"^#{1,2}\s+", "", line).strip()
                current_lines = [line]
            else:
                current_lines.append(line)
        if current_lines or not sections:
            sections.append({
                "number": sec_num,
                "label": f"Section {sec_num}",
                "title": current_title,
                "text": "\n".join(current_lines).strip(),
            })
        return sections

    first_line = next((ln.strip() for ln in raw.splitlines() if ln.strip()), path.stem)
    return [{
        "number": 1,
        "label": "Document",
        "title": first_line[:120],
        "text": raw.strip(),
    }]


def extract_document(
    file_path: str | Path,
    subject: str = "General",
    unit: str | None = None,
    tier: str = "primary",
) -> dict[str, Any]:
    """Extract structured content and metadata from a supported document."""
    path = Path(file_path).resolve()
    if not path.exists():
        return {"status": "error", "error": f"File not found: {path}"}

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTS:
        return {
            "status": "unsupported",
            "file_name": path.name,
            "file_type": ext,
            "error": (
                f"Unsupported file type '{ext}'. Supported: "
                f"{', '.join(sorted(SUPPORTED_EXTS))}"
            ),
        }

    inferred_unit = unit or infer_unit_from_path(path) or "Unspecified Unit"
    stat = path.stat()

    if ext in SUPPORTED_IMAGE_EXTS:
        return {
            "status": "ok",
            "file_path": str(path),
            "file_name": path.name,
            "file_type": ext.lstrip("."),
            "subject": subject,
            "unit": inferred_unit,
            "tier": tier,
            "lecturer": None,
            "mtime": stat.st_mtime,
            "size": stat.st_size,
            "is_image": True,
            "sections": [{
                "number": 1,
                "label": "Image",
                "title": path.stem,
                "text": f"[Image file: {path.name} — inspect directly with multimodal vision]",
                "diagrams": [{
                    "diagram_id": "image_1",
                    "location": "Image",
                    "number": 1,
                    "title": path.stem,
                    "media_refs": [str(path)],
                    "has_embedded_image": True,
                    "detected_labels": [path.stem],
                    "confidence": "medium",
                    "uncertainty": "Standalone image; inspect visually for exact components and arrows.",
                }],
            }],
        }

    try:
        if ext == ".pptx":
            sections = extract_pptx(path)
        elif ext == ".pdf":
            sections = extract_pdf(path)
        elif ext == ".docx":
            sections = extract_docx(path)
        else:
            sections = extract_text_or_md(path)
    except Exception as exc:
        return {
            "status": "error",
            "file_path": str(path),
            "file_name": path.name,
            "error": str(exc),
        }

    first_text = sections[0]["text"] if sections else ""
    lecturer = _extract_lecturer(first_text)

    return {
        "status": "ok",
        "file_path": str(path),
        "file_name": path.name,
        "file_type": ext.lstrip("."),
        "subject": subject,
        "unit": inferred_unit,
        "tier": tier,
        "lecturer": lecturer,
        "mtime": stat.st_mtime,
        "size": stat.st_size,
        "is_image": False,
        "section_count": len(sections),
        "sections": sections,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract text and metadata from study documents.")
    parser.add_argument("path", help="Path to the document.")
    parser.add_argument("--subject", default="General", help="Subject name.")
    parser.add_argument("--unit", default=None, help="Unit label (e.g., 'Unit 3').")
    parser.add_argument("--tier", choices=["primary", "exam"], default="primary", help="Source tier.")
    args = parser.parse_args()

    result = extract_document(args.path, subject=args.subject, unit=args.unit, tier=args.tier)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
