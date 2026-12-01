"""Zero-dependency JSON-RPC 2.0 stdio MCP Server for ScholarFlow Diagram Tools."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from scripts.diagram_engine import (
    generate_diagram,
    get_diagram,
    search_diagrams,
)

SERVER_INFO = {"name": "scholarflow-diagrams", "version": "1.0.0"}
PROTOCOL_VERSION = "2024-11-05"

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "search_diagrams",
        "description": "Search indexed PPT/PDF/image materials for diagrams matching a query.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_diagram",
        "description": "Retrieve a specific diagram and slide/page context by document name and slide/page number.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "document_name": {"type": "string"},
                "number": {"type": "integer"},
                "subject": {"type": "string"},
            },
            "required": ["document_name", "number"],
        },
    },
    {
        "name": "explain_diagram",
        "description": "Explain an existing diagram from uploaded material component by component.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
                "supplementary": {"type": "boolean"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "get_diagram_components",
        "description": "Extract structured components and connections for a topic diagram.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "generate_architecture_diagram",
        "description": "Generate a source-grounded technical architecture diagram.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
                "supplementary": {"type": "boolean"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "generate_flowchart",
        "description": "Generate a source-grounded flowchart for an algorithm or process.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
                "supplementary": {"type": "boolean"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "generate_exam_diagram",
        "description": "Generate a simplified, 1-3 minute hand-drawable exam diagram with drawing steps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
                "supplementary": {"type": "boolean"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "generate_uml_diagram",
        "description": "Generate a source-grounded UML diagram (Class, Sequence, Use-Case, Activity).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
                "supplementary": {"type": "boolean"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "generate_comparison_diagram",
        "description": "Generate a visual comparison diagram between two or more concepts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
                "supplementary": {"type": "boolean"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "get_diagram_drawing_steps",
        "description": "Return step-by-step instructions to draw a topic's diagram in an exam.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "get_topic_visuals",
        "description": "Retrieve all indexed visual/diagram references and generated diagram for a topic.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "subject": {"type": "string"},
                "unit": {"type": "string"},
            },
            "required": ["topic"],
        },
    },
]


def _format_structured(gen: dict[str, Any]) -> dict[str, Any]:
    """Normalize diagram_engine output into the standard MCP structured schema."""
    sources = gen.get("sources") or []
    first_src = sources[0] if sources else {}
    return {
        "status": gen.get("status"),
        "diagram_type": gen.get("diagram_type"),
        "diagram_title": gen.get("title"),
        "components": gen.get("components", []),
        "connections": gen.get("connections", []),
        "diagram_source": gen.get("mermaid"),
        "rendered_output": gen.get("svg") or gen.get("rendered_output") or gen.get("fallback"),
        "drawing_steps": gen.get("drawing_steps", []),
        "source_document": first_src.get("document"),
        "unit": first_src.get("unit"),
        "slide_or_page": first_src.get("location"),
        "confidence": "high" if gen.get("grounding_status") == "STRICT_GROUNDED" else "medium",
        "source_grounding_status": gen.get("grounding_status"),
        "message": gen.get("message"),
    }


def call_tool(
    name: str,
    arguments: dict[str, Any],
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Execute an MCP diagram tool and return structured data."""
    if name == "search_diagrams":
        return search_diagrams(
            arguments["query"],
            subject=arguments.get("subject"),
            unit=arguments.get("unit"),
            data_dir=data_dir,
        )
    if name == "get_diagram":
        return get_diagram(
            arguments["document_name"],
            int(arguments["number"]),
            subject=arguments.get("subject"),
            data_dir=data_dir,
        )

    mode_map = {
        "explain_diagram": "EXPLAIN_DIAGRAM",
        "get_diagram_components": "EXPLAIN_DIAGRAM",
        "generate_architecture_diagram": "GENERATE_ARCHITECTURE",
        "generate_flowchart": "FLOWCHART",
        "generate_exam_diagram": "EXAM_DIAGRAM",
        "generate_uml_diagram": "UML_DIAGRAM",
        "generate_comparison_diagram": "COMPARISON_DIAGRAM",
        "get_diagram_drawing_steps": "DIAGRAM_TO_STEPS",
        "get_topic_visuals": "GENERATE_ARCHITECTURE",
    }
    if name in mode_map:
        gen = generate_diagram(
            arguments["topic"],
            mode=mode_map[name],
            subject=arguments.get("subject"),
            unit=arguments.get("unit"),
            supplementary=bool(arguments.get("supplementary", False)),
            data_dir=data_dir,
        )
        out = _format_structured(gen)
        if name == "get_topic_visuals":
            out["indexed_visuals"] = search_diagrams(
                arguments["topic"],
                subject=arguments.get("subject"),
                unit=arguments.get("unit"),
                data_dir=data_dir,
            )
        return out

    raise ValueError(f"Unknown tool: {name}")


def handle_jsonrpc_request(
    req: dict[str, Any],
    data_dir: str | Path | None = None,
) -> dict[str, Any] | None:
    """Handle a single JSON-RPC 2.0 MCP request."""
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }
    elif method == "tools/list":
        result = {"tools": TOOL_DEFINITIONS}
    elif method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments") or {}
        try:
            payload = call_tool(tool_name, tool_args, data_dir=data_dir)
            result = {
                "content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}],
                "isError": False,
            }
        except Exception as exc:
            result = {
                "content": [{"type": "text", "text": f"Tool error: {exc}"}],
                "isError": True,
            }
    else:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def run_stdio_server(data_dir: str | Path | None = None) -> None:
    """Run the MCP server reading line-delimited JSON-RPC 2.0 from stdin."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_jsonrpc_request(req, data_dir=data_dir)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    run_stdio_server()
