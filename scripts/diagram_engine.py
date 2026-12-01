"""Visual Learning & Diagram Generation Engine for ScholarFlow.

Supports 19 diagram types, 10 diagram modes, strict SYLLABUS LOCK grounding,
Supplementary Knowledge Mode labeling, Exam Diagram simplification, and
multi-format rendering (Mermaid, SVG, Matplotlib, interactive HTML, fallback).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from scripts.diagram_renderer import (
    render_interactive_html,
    render_math_graph,
    render_with_fallback,
)
from scripts.index_documents import load_index
from scripts.search_documents import search_documents
from scripts.storage import get_data_dir

DIAGRAM_TYPES = [
    "System Architecture Diagram",
    "AI/ML/DL Model Architecture",
    "Neural Network Architecture",
    "Flowchart",
    "Algorithm Flow Diagram",
    "Block Diagram",
    "Data Flow Diagram (DFD)",
    "UML Class Diagram",
    "UML Sequence Diagram",
    "UML Use-Case Diagram",
    "UML Activity Diagram",
    "ER Diagram",
    "Network Diagram",
    "Process Diagram",
    "Pipeline Diagram",
    "Comparison Diagram",
    "Mathematical Graph",
    "Decision Tree",
    "Training and Inference Pipeline",
]

DIAGRAM_MODES = {
    "EXPLAIN_DIAGRAM",
    "REPRODUCE_DIAGRAM",
    "GENERATE_ARCHITECTURE",
    "EXAM_DIAGRAM",
    "FLOWCHART",
    "UML_DIAGRAM",
    "COMPARISON_DIAGRAM",
    "DIAGRAM_TO_STEPS",
    "DIAGRAM_TO_TEXT",
    "GRAPH_MODE",
}

_SUPPLEMENTARY_TEMPLATES: dict[str, dict[str, Any]] = {
    "rag": {
        "title": "RAG (Retrieval-Augmented Generation) Architecture",
        "diagram_type": "AI/ML/DL Model Architecture",
        "nodes": [
            {"id": "query", "label": "User Query", "kind": "start", "description": "Input question from user"},
            {"id": "embed", "label": "Query Embedding", "kind": "process", "description": "Encodes query into vector"},
            {"id": "vdb", "label": "Vector Database", "kind": "data", "description": "Stores indexed document chunks"},
            {"id": "ctx", "label": "Retrieved Context", "kind": "process", "description": "Top-k relevant passages"},
            {"id": "llm", "label": "LLM Generator", "kind": "layer", "description": "Generates answer grounded in context"},
            {"id": "ans", "label": "Final Response", "kind": "end", "description": "Grounded output returned to user"},
        ],
        "edges": [
            {"from": "query", "to": "embed", "label": "encode"},
            {"from": "embed", "to": "vdb", "label": "similarity search"},
            {"from": "vdb", "to": "ctx", "label": "top-k chunks"},
            {"from": "ctx", "to": "llm", "label": "augmented prompt"},
            {"from": "llm", "to": "ans", "label": "generate"},
        ],
    },
    "cnn": {
        "title": "Convolutional Neural Network (CNN) Architecture",
        "diagram_type": "Neural Network Architecture",
        "nodes": [
            {"id": "inp", "label": "Input Image", "kind": "start", "description": "Raw pixel tensor"},
            {"id": "conv", "label": "Convolution + ReLU", "kind": "layer", "description": "Extracts spatial feature maps"},
            {"id": "pool", "label": "Pooling Layer", "kind": "layer", "description": "Downsamples spatial dimensions"},
            {"id": "flat", "label": "Flatten", "kind": "process", "description": "Converts 2D maps to 1D vector"},
            {"id": "fc", "label": "Fully Connected", "kind": "layer", "description": "High-level reasoning"},
            {"id": "out", "label": "Softmax Output", "kind": "end", "description": "Class probabilities"},
        ],
        "edges": [
            {"from": "inp", "to": "conv", "label": "features"},
            {"from": "conv", "to": "pool", "label": "subsample"},
            {"from": "pool", "to": "flat", "label": "reshape"},
            {"from": "flat", "to": "fc", "label": "dense"},
            {"from": "fc", "to": "out", "label": "classify"},
        ],
    },
    "client-server": {
        "title": "Client-Server Architecture",
        "diagram_type": "System Architecture Diagram",
        "nodes": [
            {"id": "client", "label": "Client", "kind": "actor", "description": "Sends service requests"},
            {"id": "net", "label": "Network / Protocol", "kind": "process", "description": "Transports request/response"},
            {"id": "server", "label": "Server", "kind": "component", "description": "Processes logic and returns response"},
            {"id": "db", "label": "Database", "kind": "data", "description": "Persistent storage"},
        ],
        "edges": [
            {"from": "client", "to": "net", "label": "request"},
            {"from": "net", "to": "server", "label": "deliver"},
            {"from": "server", "to": "db", "label": "query"},
            {"from": "server", "to": "client", "label": "response"},
        ],
    },
}


def detect_diagram_type(topic: str, mode: str = "GENERATE_ARCHITECTURE") -> str:
    """Automatically identify the best diagram type from topic and mode."""
    low = topic.lower()
    if mode == "GRAPH_MODE" or any(k in low for k in ("graph", "curve", "plot", "loss", "gradient descent")):
        return "Mathematical Graph"
    if mode == "COMPARISON_DIAGRAM" or any(k in low for k in ("compare", "vs", "versus", "difference")):
        return "Comparison Diagram"
    if "sequence" in low:
        return "UML Sequence Diagram"
    if "class diagram" in low:
        return "UML Class Diagram"
    if "use case" in low or "use-case" in low:
        return "UML Use-Case Diagram"
    if "activity" in low:
        return "UML Activity Diagram"
    if mode == "UML_DIAGRAM" or "uml" in low:
        return "UML Class Diagram"
    if "er diagram" in low or "entity relationship" in low:
        return "ER Diagram"
    if "dfd" in low or "data flow" in low:
        return "Data Flow Diagram (DFD)"
    if "decision tree" in low or "id3" in low or "cart" in low:
        return "Decision Tree"
    if "training" in low and "inference" in low:
        return "Training and Inference Pipeline"
    if "pipeline" in low:
        return "Pipeline Diagram"
    if "network" in low or "osi" in low or "tcp" in low:
        return "Network Diagram"
    if any(k in low for k in ("cnn", "rnn", "lstm", "gru", "neural", "transformer", "perceptron")):
        return "Neural Network Architecture"
    if any(k in low for k in ("rag", "model", "machine learning", "deep learning")):
        return "AI/ML/DL Model Architecture"
    if mode == "FLOWCHART" or "flowchart" in low:
        return "Flowchart"
    if "algorithm" in low:
        return "Algorithm Flow Diagram"
    if "block" in low:
        return "Block Diagram"
    if "process" in low:
        return "Process Diagram"
    return "System Architecture Diagram"


def search_diagrams(
    query: str,
    subject: str | None = None,
    unit: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Search indexed documents for slides/pages containing diagrams or visual elements."""
    index_data, _ = load_index(data_dir=data_dir)
    docs = index_data.get("documents", {})
    q_tokens = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) > 1]
    matches: list[dict[str, Any]] = []

    for doc in docs.values():
        if subject and doc.get("subject", "").lower() != subject.lower():
            continue
        if unit and doc.get("unit", "").lower() != unit.lower():
            continue
        for sec in doc.get("sections", []):
            diags = sec.get("diagrams", [])
            if not diags:
                continue
            haystack = f"{sec.get('title', '')} {sec.get('text', '')}".lower()
            score = sum(1 for t in q_tokens if t in haystack)
            if not q_tokens or score > 0:
                for d in diags:
                    matches.append({
                        "score": score,
                        "subject": doc.get("subject"),
                        "unit": doc.get("unit"),
                        "document": doc.get("file_name"),
                        "location": sec.get("label"),
                        "number": sec.get("number"),
                        "diagram": d,
                        "text_excerpt": (sec.get("text") or "")[:300],
                    })

    matches.sort(key=lambda m: m["score"], reverse=True)
    return {"query": query, "count": len(matches), "diagrams": matches}


def get_diagram(
    document_name: str,
    number: int,
    subject: str | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Retrieve a specific diagram and its slide/page context by document and slide/page number."""
    index_data, _ = load_index(data_dir=data_dir)
    for doc in index_data.get("documents", {}).values():
        if doc.get("file_name", "").lower() != document_name.lower():
            continue
        if subject and doc.get("subject", "").lower() != subject.lower():
            continue
        for sec in doc.get("sections", []):
            if sec.get("number") == number:
                return {
                    "found": True,
                    "subject": doc.get("subject"),
                    "unit": doc.get("unit"),
                    "document": doc.get("file_name"),
                    "location": sec.get("label"),
                    "title": sec.get("title"),
                    "text": sec.get("text"),
                    "diagrams": sec.get("diagrams", []),
                }
    return {"found": False, "message": f"No slide/page {number} found in '{document_name}'."}


def _extract_flow_from_text(text: str, title: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract source-grounded nodes and edges strictly from text lines/arrows."""
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen_labels: dict[str, str] = {}

    def add_node(raw_label: str, kind: str = "component") -> str:
        clean = " ".join(raw_label.strip().split())
        key = clean.lower()
        if key in seen_labels:
            return seen_labels[key]
        nid = f"n{len(nodes) + 1}"
        seen_labels[key] = nid
        nodes.append({"id": nid, "label": clean, "kind": kind, "description": clean})
        return nid

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("[Speaker Notes]"):
            continue
        # Look for explicit arrow chains like "Input -> Conv -> Pool -> Output"
        if "->" in stripped or "=>" in stripped or "→" in stripped:
            parts = re.split(r"\s*(?:->|=>|→)\s*", stripped)
            parts = [p.strip(" -•*") for p in parts if p.strip(" -•*")]
            if len(parts) >= 2:
                prev_id = None
                for i, part in enumerate(parts):
                    kind = "start" if i == 0 else ("end" if i == len(parts) - 1 else "layer")
                    cur_id = add_node(part, kind=kind)
                    if prev_id:
                        edges.append({"from": prev_id, "to": cur_id, "label": ""})
                    prev_id = cur_id
            continue

        # Look for numbered/bulleted components
        m = re.match(r"^(?:[-*•]|\d+[.)]|Step\s+\d+:?|Layer\s+\d+:?)\s*(.+)", stripped, re.IGNORECASE)
        if m:
            item = m.group(1).strip()
            if 2 <= len(item) <= 80 and not item.lower().startswith("lecturer:"):
                add_node(item, kind="component")

    # If sequential components were found without explicit arrows, connect them linearly only if >= 2
    if len(nodes) >= 2 and not edges:
        for i in range(len(nodes) - 1):
            edges.append({"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "label": "next"})

    if not nodes and title:
        add_node(title, kind="component")

    return nodes, edges


def build_drawing_steps(spec: dict[str, Any]) -> list[str]:
    """Generate step-by-step exam drawing instructions from a diagram spec."""
    nodes = spec.get("nodes", [])
    edges = spec.get("edges", [])
    if not nodes:
        return ["No components available to generate drawing steps."]

    steps = [
        f"1. Write the title at the top: '{spec.get('title', 'Diagram')}'.",
        f"2. Draw the first block/shape: '{nodes[0]['label']}' on the {'left' if spec.get('direction', 'LR') == 'LR' else 'top'}.",
    ]
    for idx, node in enumerate(nodes[1:], start=3):
        steps.append(f"{idx}. Add '{node['label']}' next in sequence and label it clearly.")
    if edges:
        steps.append(f"{len(steps) + 1}. Connect the blocks with {len(edges)} directional arrow(s) showing flow.")
    steps.append(f"{len(steps) + 1}. Double-check all labels so none are omitted.")
    return steps


def generate_diagram(
    topic: str,
    mode: str = "GENERATE_ARCHITECTURE",
    subject: str | None = None,
    unit: str | None = None,
    supplementary: bool = False,
    save_artifacts: bool = False,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Generate, explain, or simplify a diagram with strict SYLLABUS LOCK grounding."""
    norm_mode = mode.upper()
    if norm_mode not in DIAGRAM_MODES:
        norm_mode = "GENERATE_ARCHITECTURE"

    diagram_type = detect_diagram_type(topic, mode=norm_mode)
    search_res = search_documents(topic, subject=subject, unit=unit, data_dir=data_dir)
    hits = search_res.get("hits", [])

    # Filter out false-positive hits that only matched generic words like "architecture" or "diagram"
    generic_words = {
        "architecture", "diagram", "flowchart", "uml", "graph", "chart",
        "model", "system", "pipeline", "draw", "explain", "generate", "in", "exam",
    }
    core_tokens = [
        t for t in re.findall(r"[a-z0-9]+", topic.lower())
        if len(t) > 1 and t not in generic_words
    ]
    if core_tokens and hits:
        hits = [
            h for h in hits
            if any(ct in f"{h.get('topic', '')} {h.get('snippet', '')}".lower() for ct in core_tokens)
        ]

    # Handle GRAPH_MODE (e.g., Gradient Descent curve)
    if norm_mode == "GRAPH_MODE" or diagram_type == "Mathematical Graph":
        has_math_in_source = any(
            any(sym in h.get("snippet", "") for sym in ("=", "theta", "loss", "J(", "sigmoid", "ReLU", "gradient"))
            for h in hits
        )
        if not has_math_in_source and not supplementary:
            return {
                "status": "NOT_FOUND",
                "mode": norm_mode,
                "diagram_type": "Mathematical Graph",
                "grounding_status": "STRICT_NOT_FOUND",
                "message": (
                    "Your uploaded materials do not contain enough mathematical/curve details to plot "
                    f"'{topic}' under SYLLABUS LOCK. Enable Supplementary Knowledge Mode to plot a standard curve."
                ),
            }
        out_img = get_data_dir(data_dir) / "diagrams" / f"{re.sub(r'[^a-z0-9]+', '_', topic.lower())}.png"
        graph_res = render_math_graph(topic, out_img, title=topic)
        return {
            "status": graph_res["status"],
            "mode": norm_mode,
            "diagram_type": "Mathematical Graph",
            "title": topic,
            "grounding_status": "SUPPLEMENTARY — NOT PRESENT IN UPLOADED MATERIAL" if not has_math_in_source else "STRICT_GROUNDED",
            "supplementary": not has_math_in_source,
            "rendered_output": graph_res,
            "sources": [
                {"document": h["document"], "unit": h["unit"], "location": h["location"]}
                for h in hits[:3]
            ],
        }

    #Strict mode with no hits
    if not hits and not supplementary:
        return {
            "status": "NOT_FOUND",
            "mode": norm_mode,
            "diagram_type": diagram_type,
            "grounding_status": "STRICT_NOT_FOUND",
            "message": (
                f"I couldn't find '{topic}' in your uploaded study materials. "
                "Under SYLLABUS LOCK, I have not fabricated a diagram from outside your syllabus."
            ),
        }

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []

    if hits:
        top = hits[0]
        # Retrieve full section text for accurate extraction
        full_sec = get_diagram(top["document"], top["number"], subject=top["subject"], data_dir=data_dir)
        sec_text = full_sec.get("text", top.get("snippet", ""))
        nodes, edges = _extract_flow_from_text(sec_text, top.get("topic", topic))
        sources = [
            {"document": h["document"], "unit": h["unit"], "location": h["location"]}
            for h in hits[:3]
        ]

    used_supplementary = False
    if (not hits or len(nodes) <= 1) and supplementary:
        low_topic = topic.lower()
        tpl = next((v for k, v in _SUPPLEMENTARY_TEMPLATES.items() if k in low_topic), None)
        if tpl:
            nodes = tpl["nodes"]
            edges = tpl["edges"]
            diagram_type = tpl["diagram_type"]
            used_supplementary = True
        elif not hits:
            nodes = [
                {"id": "n1", "label": f"{topic} Input", "kind": "start", "description": "Input"},
                {"id": "n2", "label": f"{topic} Core Process", "kind": "process", "description": "Processing"},
                {"id": "n3", "label": f"{topic} Output", "kind": "end", "description": "Output"},
            ]
            edges = [
                {"from": "n1", "to": "n2", "label": "input"},
                {"from": "n2", "to": "n3", "label": "output"},
            ]
            used_supplementary = True

    # EXAM_DIAGRAM simplification (hand-drawable in 1-3 mins: max 6 concise nodes)
    if norm_mode == "EXAM_DIAGRAM" and len(nodes) > 6:
        nodes = nodes[:6]
        valid_ids = {n["id"] for n in nodes}
        edges = [e for e in edges if e["from"] in valid_ids and e["to"] in valid_ids]

    spec: dict[str, Any] = {
        "title": topic if used_supplementary else (hits[0]["topic"] if hits else topic),
        "diagram_type": diagram_type,
        "mode": norm_mode,
        "direction": "TD" if norm_mode == "FLOWCHART" or diagram_type in {"Flowchart", "Decision Tree"} else "LR",
        "nodes": nodes,
        "edges": edges,
        "supplementary": used_supplementary,
        "grounding_status": (
            "SUPPLEMENTARY — NOT PRESENT IN UPLOADED MATERIAL"
            if used_supplementary
            else ("STRICT_GROUNDED" if len(nodes) >= 2 else "PARTIAL")
        ),
    }

    rendered = render_with_fallback(spec)
    drawing_steps = build_drawing_steps(spec)

    artifact_paths: dict[str, str] = {}
    if save_artifacts and rendered.get("status") == "ok":
        diag_dir = get_data_dir(data_dir) / "diagrams"
        diag_dir.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_") or "diagram"
        svg_path = diag_dir / f"{slug}.svg"
        html_path = diag_dir / f"{slug}.html"
        svg_path.write_text(rendered["svg"], encoding="utf-8")
        html_path.write_text(
            render_interactive_html(spec, rendered["svg"], rendered["mermaid"]),
            encoding="utf-8",
        )
        artifact_paths = {"svg_path": str(svg_path), "interactive_html_path": str(html_path)}

    return {
        "status": rendered.get("status", "ok"),
        "mode": norm_mode,
        "diagram_type": diagram_type,
        "title": spec["title"],
        "grounding_status": spec["grounding_status"],
        "supplementary": used_supplementary,
        "components": nodes,
        "connections": edges,
        "drawing_steps": drawing_steps,
        "mermaid": rendered.get("mermaid"),
        "svg": rendered.get("svg"),
        "fallback": rendered.get("fallback"),
        "validation": rendered.get("validation"),
        "sources": sources,
        "artifacts": artifact_paths,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Visual Learning & Diagram Generation Engine.")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate a diagram for a topic.")
    gen.add_argument("topic")
    gen.add_argument("--mode", default="GENERATE_ARCHITECTURE", choices=sorted(DIAGRAM_MODES))
    gen.add_argument("--subject", default=None)
    gen.add_argument("--unit", default=None)
    gen.add_argument("--supplementary", action="store_true")
    gen.add_argument("--save", action="store_true", help="Save SVG and interactive HTML artifacts.")

    srch = sub.add_parser("search", help="Search indexed diagrams.")
    srch.add_argument("query")
    srch.add_argument("--subject", default=None)
    srch.add_argument("--unit", default=None)

    args = parser.parse_args()
    if args.command == "generate":
        res = generate_diagram(
            args.topic,
            mode=args.mode,
            subject=args.subject,
            unit=args.unit,
            supplementary=args.supplementary,
            save_artifacts=args.save,
            data_dir=args.data_dir,
        )
    else:
        res = search_diagrams(args.query, subject=args.subject, unit=args.unit, data_dir=args.data_dir)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
