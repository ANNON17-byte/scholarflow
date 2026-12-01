"""Deterministic diagram validation, Mermaid, SVG, Matplotlib, HTML, and fallback renderers."""

from __future__ import annotations

import html
import math
import re
from pathlib import Path
from typing import Any

_NODE_SHAPES = {
    "start": ("([", "])"),
    "end": ("([", "])"),
    "decision": ("{", "}"),
    "data": ("[(", ")]"),
    "store": ("[(", ")]"),
    "process": ("[", "]"),
    "layer": ("[", "]"),
    "component": ("[", "]"),
    "actor": ("((", "))"),
}


def validate_diagram_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """Validate nodes, edges, labels, and source-grounding fields of a diagram spec."""
    errors: list[str] = []
    warnings: list[str] = []

    nodes = spec.get("nodes", [])
    edges = spec.get("edges", [])

    if not nodes:
        errors.append("Diagram has no nodes/components.")

    node_ids: set[str] = set()
    for idx, node in enumerate(nodes):
        nid = str(node.get("id", "")).strip()
        label = str(node.get("label", "")).strip()
        if not nid:
            errors.append(f"Node at index {idx} is missing an 'id'.")
        elif nid in node_ids:
            errors.append(f"Duplicate node id '{nid}'.")
        else:
            node_ids.add(nid)
        if not label:
            warnings.append(f"Node '{nid or idx}' has an empty label.")

    for idx, edge in enumerate(edges):
        src = str(edge.get("from", "")).strip()
        dst = str(edge.get("to", "")).strip()
        if src not in node_ids:
            errors.append(f"Edge {idx} references unknown source node '{src}'.")
        if dst not in node_ids:
            errors.append(f"Edge {idx} references unknown target node '{dst}'.")

    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}


def _safe_mermaid_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", raw.strip())
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"N_{cleaned}"
    return cleaned


def _safe_mermaid_label(raw: str) -> str:
    return raw.replace('"', "'").replace("\n", " ").strip()


def to_mermaid(spec: dict[str, Any]) -> str:
    """Generate Mermaid diagram source from a validated diagram spec."""
    d_type = spec.get("diagram_type", "Flowchart")
    direction = spec.get("direction", "TD" if "Flowchart" in d_type or "Tree" in d_type else "LR")
    nodes = spec.get("nodes", [])
    edges = spec.get("edges", [])

    if d_type == "UML Sequence Diagram":
        lines = ["sequenceDiagram"]
        for node in nodes:
            nid = _safe_mermaid_id(node["id"])
            lbl = _safe_mermaid_label(node["label"])
            lines.append(f"    participant {nid} as {lbl}")
        for edge in edges:
            src = _safe_mermaid_id(edge["from"])
            dst = _safe_mermaid_id(edge["to"])
            lbl = _safe_mermaid_label(edge.get("label", "message")) or "message"
            lines.append(f"    {src}->>{dst}: {lbl}")
        return "\n".join(lines)

    if d_type == "UML Class Diagram":
        lines = ["classDiagram"]
        for node in nodes:
            nid = _safe_mermaid_id(node["id"])
            lbl = _safe_mermaid_label(node["label"])
            lines.append(f"    class {nid}[\"{lbl}\"]")
        for edge in edges:
            src = _safe_mermaid_id(edge["from"])
            dst = _safe_mermaid_id(edge["to"])
            lbl = _safe_mermaid_label(edge.get("label", ""))
            suffix = f" : {lbl}" if lbl else ""
            lines.append(f"    {src} --> {dst}{suffix}")
        return "\n".join(lines)

    if d_type == "ER Diagram":
        lines = ["erDiagram"]
        for edge in edges:
            src = _safe_mermaid_id(edge["from"]).upper()
            dst = _safe_mermaid_id(edge["to"]).upper()
            lbl = _safe_mermaid_label(edge.get("label", "relates_to")) or "relates_to"
            lines.append(f"    {src} ||--o{{ {dst} : \"{lbl}\"")
        if not edges:
            for node in nodes:
                lines.append(f"    {_safe_mermaid_id(node['id']).upper()} {{}}")
        return "\n".join(lines)

    lines = [f"flowchart {direction}"]
    id_map: dict[str, str] = {}
    for node in nodes:
        nid = _safe_mermaid_id(node["id"])
        id_map[node["id"]] = nid
        lbl = _safe_mermaid_label(node["label"])
        kind = node.get("kind", "process").lower()
        open_tok, close_tok = _NODE_SHAPES.get(kind, ("[", "]"))
        lines.append(f'    {nid}{open_tok}"{lbl}"{close_tok}')

    for edge in edges:
        src = id_map.get(edge["from"], _safe_mermaid_id(edge["from"]))
        dst = id_map.get(edge["to"], _safe_mermaid_id(edge["to"]))
        lbl = _safe_mermaid_label(edge.get("label", ""))
        if lbl:
            lines.append(f'    {src} -->|"{lbl}"| {dst}')
        else:
            lines.append(f"    {src} --> {dst}")

    return "\n".join(lines)


def validate_mermaid_syntax(mermaid_src: str) -> dict[str, Any]:
    """Perform structural syntax validation on Mermaid source."""
    lines = [ln.strip() for ln in mermaid_src.splitlines() if ln.strip()]
    if not lines:
        return {"valid": False, "errors": ["Empty Mermaid source."]}
    valid_headers = ("flowchart ", "graph ", "sequenceDiagram", "classDiagram", "erDiagram")
    if not lines[0].startswith(valid_headers):
        return {"valid": False, "errors": [f"Invalid Mermaid header: '{lines[0]}'"]}
    if mermaid_src.count('"') % 2 != 0:
        return {"valid": False, "errors": ["Unbalanced double quotes in Mermaid source."]}
    return {"valid": True, "errors": []}


def to_svg(spec: dict[str, Any]) -> str:
    """Render a clean, non-overlapping, scalable SVG diagram from a diagram spec."""
    nodes = spec.get("nodes", [])
    edges = spec.get("edges", [])
    title = html.escape(str(spec.get("title", "Diagram")))
    grounding_label = (
        "SUPPLEMENTARY — NOT PRESENT IN UPLOADED MATERIAL"
        if spec.get("supplementary")
        else f"SOURCE-GROUNDED ({spec.get('grounding_status', 'STRICT')})"
    )
    direction = spec.get("direction", "LR")

    box_w, box_h = 170, 56
    gap_x, gap_y = 60, 48
    pad_x, pad_y = 40, 72

    # Compute simple grid/layered coordinates so nodes never overlap
    positions: dict[str, tuple[int, int]] = {}
    max_per_row = 4 if direction == "LR" else 3
    for idx, node in enumerate(nodes):
        if direction == "LR":
            col = idx % max_per_row
            row = idx // max_per_row
        else:
            row = idx
            col = 0
        x = pad_x + col * (box_w + gap_x)
        y = pad_y + row * (box_h + gap_y)
        positions[node["id"]] = (x, y)

    max_x = max((x for x, _ in positions.values()), default=pad_x) + box_w + pad_x
    max_y = max((y for _, y in positions.values()), default=pad_y) + box_h + pad_y
    width = max(520, max_x)
    height = max(220, max_y)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" font-family="Segoe UI, Arial, sans-serif">',
        "<defs>",
        '  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>',
        "  </marker>",
        "</defs>",
        f'<rect width="{width}" height="{height}" fill="#f8fafc" rx="8"/>',
        f'<text x="20" y="28" font-size="16" font-weight="bold" fill="#0f172a">{title}</text>',
        f'<text x="20" y="46" font-size="11" fill="#475569">{html.escape(grounding_label)}</text>',
    ]

    # Draw edges first so boxes sit cleanly on top
    for edge in edges:
        if edge["from"] not in positions or edge["to"] not in positions:
            continue
        x1, y1 = positions[edge["from"]]
        x2, y2 = positions[edge["to"]]
        if direction == "LR":
            sx, sy = x1 + box_w, y1 + box_h // 2
            ex, ey = x2, y2 + box_h // 2
        else:
            sx, sy = x1 + box_w // 2, y1 + box_h
            ex, ey = x2 + box_w // 2, y2
        parts.append(
            f'<line x1="{sx}" y1="{sy}" x2="{ex}" y2="{ey}" '
            f'stroke="#334155" stroke-width="2" marker-end="url(#arrow)"/>'
        )
        elbl = str(edge.get("label", "")).strip()
        if elbl:
            mx, my = (sx + ex) // 2, (sy + ey) // 2 - 6
            parts.append(
                f'<text x="{mx}" y="{my}" font-size="10" text-anchor="middle" fill="#1e293b">'
                f"{html.escape(elbl[:28])}</text>"
            )

    # Draw nodes
    for node in nodes:
        x, y = positions[node["id"]]
        kind = node.get("kind", "process").lower()
        fill = "#dbeafe" if kind in {"layer", "component"} else (
            "#fef3c7" if kind == "decision" else (
                "#dcfce7" if kind in {"start", "end"} else "#e2e8f0"
            )
        )
        rx = "24" if kind in {"start", "end"} else "8"
        parts.append(
            f'<g class="diagram-node" data-id="{html.escape(node["id"])}">'
            f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="{rx}" '
            f'fill="{fill}" stroke="#1e293b" stroke-width="1.5"/>'
        )
        lbl = str(node.get("label", node["id"]))
        short = lbl[:24] + ("…" if len(lbl) > 24 else "")
        parts.append(
            f'<text x="{x + box_w // 2}" y="{y + box_h // 2 + 4}" font-size="12" '
            f'font-weight="600" text-anchor="middle" fill="#0f172a">{html.escape(short)}</text></g>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def to_text_fallback(spec: dict[str, Any]) -> str:
    """Produce a readable structured text / ASCII fallback diagram."""
    lines = [f"[{spec.get('title', 'Diagram')}] ({spec.get('diagram_type', 'Diagram')})"]
    if spec.get("supplementary"):
        lines.append("LABEL: SUPPLEMENTARY — NOT PRESENT IN UPLOADED MATERIAL")
    lines.append("Components:")
    for n in spec.get("nodes", []):
        desc = f" — {n['description']}" if n.get("description") else ""
        lines.append(f"  * {n['label']} ({n.get('kind', 'component')}){desc}")
    if spec.get("edges"):
        lines.append("Flow / Connections:")
        node_map = {n["id"]: n["label"] for n in spec.get("nodes", [])}
        for e in spec["edges"]:
            lbl = f" [{e['label']}]" if e.get("label") else ""
            lines.append(f"  {node_map.get(e['from'], e['from'])} -->{lbl} {node_map.get(e['to'], e['to'])}")
    return "\n".join(lines)


def render_interactive_html(spec: dict[str, Any], svg_content: str, mermaid_src: str) -> str:
    """Generate a self-contained interactive HTML diagram viewer (zoom, download, copy, step highlight)."""
    title = html.escape(str(spec.get("title", "Interactive Diagram")))
    nodes_json = html.escape(str([{"id": n["id"], "label": n["label"], "desc": n.get("description", "")} for n in spec.get("nodes", [])]))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{title}</title>
<style>
  body {{ font-family: Segoe UI, Arial, sans-serif; margin: 16px; background: #f8fafc; color: #0f172a; }}
  .toolbar {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }}
  button {{ padding: 6px 12px; border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; cursor: pointer; }}
  button:hover {{ background: #e2e8f0; }}
  .canvas {{ border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; overflow: auto; padding: 12px; }}
  #svg-wrap {{ transform-origin: top left; transition: transform 0.15s ease; }}
  pre {{ background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 6px; overflow-x: auto; }}
</style>
</head>
<body>
  <h2>{title}</h2>
  <div class="toolbar">
    <button onclick="zoom(0.15)">Zoom +</button>
    <button onclick="zoom(-0.15)">Zoom -</button>
    <button onclick="resetZoom()">Reset</button>
    <button onclick="document.documentElement.requestFullscreen()">Full Screen</button>
    <button onclick="downloadSvg()">Download SVG</button>
    <button onclick="copyMermaid()">Copy Mermaid</button>
  </div>
  <div class="canvas"><div id="svg-wrap">{svg_content}</div></div>
  <details style="margin-top:12px;">
    <summary>Mermaid Source</summary>
    <pre id="mermaid-src">{html.escape(mermaid_src)}</pre>
  </details>
  <script>
    let scale = 1.0;
    function zoom(delta) {{ scale = Math.max(0.4, Math.min(2.5, scale + delta)); document.getElementById('svg-wrap').style.transform = 'scale(' + scale + ')'; }}
    function resetZoom() {{ scale = 1.0; document.getElementById('svg-wrap').style.transform = 'scale(1)'; }}
    function copyMermaid() {{ navigator.clipboard.writeText(document.getElementById('mermaid-src').innerText); }}
    function downloadSvg() {{
      const blob = new Blob([document.getElementById('svg-wrap').innerHTML], {{type: 'image/svg+xml'}});
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'diagram.svg'; a.click();
    }}
  </script>
  <!-- Components metadata: {nodes_json} -->
</body>
</html>"""


def render_math_graph(
    graph_kind: str,
    output_path: str | Path,
    title: str = "Mathematical Graph",
    force_fail: bool = False,
) -> dict[str, Any]:
    """Render a mathematical plot via Matplotlib, falling back gracefully on failure."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        if force_fail:
            raise RuntimeError("Simulated rendering failure")
        import matplotlib  # type: ignore
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # type: ignore

        xs = [i * 0.1 for i in range(-50, 51)]
        low = graph_kind.lower()
        if "gradient" in low or "loss" in low:
            ys = [x * x for x in xs]
            x_lbl, y_lbl = "Parameter (theta)", "Loss J(theta)"
        elif "sigmoid" in low:
            ys = [1.0 / (1.0 + math.exp(-x)) for x in xs]
            x_lbl, y_lbl = "z", "sigma(z)"
        elif "relu" in low:
            ys = [max(0.0, x) for x in xs]
            x_lbl, y_lbl = "z", "ReLU(z)"
        else:
            ys = [x for x in xs]
            x_lbl, y_lbl = "x", "f(x)"

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.plot(xs, ys, linewidth=2, color="#2563eb")
        if "gradient" in low or "loss" in low:
            step_x = [4.0, 2.8, 1.9, 1.2, 0.6, 0.2]
            step_y = [v * v for v in step_x]
            ax.scatter(step_x, step_y, color="#dc2626", zorder=5, label="Gradient steps")
            ax.legend()
        ax.set_title(title)
        ax.set_xlabel(x_lbl)
        ax.set_ylabel(y_lbl)
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(out, format=out.suffix.lstrip(".") or "png")
        plt.close(fig)
        return {"status": "ok", "rendered_path": str(out), "renderer": "matplotlib"}
    except Exception as exc:
        return {
            "status": "fallback",
            "renderer": "text_fallback",
            "error": str(exc),
            "fallback": f"[{title}] Mathematical curve ({graph_kind}) could not be plotted ({exc}).",
        }


def render_with_fallback(spec: dict[str, Any]) -> dict[str, Any]:
    """Validate and render a diagram spec to Mermaid, SVG, and text fallback."""
    validation = validate_diagram_spec(spec)
    if not validation["valid"]:
        return {
            "status": "invalid",
            "validation": validation,
            "fallback": to_text_fallback(spec),
        }

    try:
        mermaid_src = to_mermaid(spec)
        m_val = validate_mermaid_syntax(mermaid_src)
        svg_src = to_svg(spec)
        return {
            "status": "ok",
            "validation": validation,
            "mermaid_validation": m_val,
            "mermaid": mermaid_src,
            "svg": svg_src,
            "fallback": to_text_fallback(spec),
        }
    except Exception as exc:
        return {
            "status": "fallback",
            "error": str(exc),
            "fallback": to_text_fallback(spec),
        }
