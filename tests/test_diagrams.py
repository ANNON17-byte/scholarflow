"""Acceptance and unit tests for the Visual Learning & Diagram Generation Engine and MCP Server."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.test_helpers import create_sample_pptx
from scripts.diagram_engine import generate_diagram, get_diagram, search_diagrams
from scripts.diagram_renderer import (
    render_interactive_html,
    render_math_graph,
    render_with_fallback,
    validate_diagram_spec,
)
from scripts.index_documents import index_path
from scripts.mcp_server import handle_jsonrpc_request


class TestDiagramEngineAndMCP(unittest.TestCase):
    def _seed_dl_library(self, tmp_path: Path) -> Path:
        data_dir = tmp_path / "data"
        docs_dir = tmp_path / "docs"
        dl_pptx = create_sample_pptx(
            docs_dir / "DL_Unit_3_CNN.pptx",
            [
                (
                    "CNN Architecture Diagram",
                    [
                        "Input Image -> Convolution + ReLU -> Pooling Layer -> Flatten -> Fully Connected -> Output",
                        "Convolutional layer extracts spatial features.",
                    ],
                    "Exam favorite 5-mark diagram",
                ),
                (
                    "Gradient Descent Optimization",
                    [
                        "Loss J(theta) = 1/2 * (y_hat - y)^2",
                        "theta = theta - lr * gradient",
                    ],
                    "",
                ),
            ],
        )
        index_path(dl_pptx, subject="Deep Learning", unit="Unit 3", data_dir=data_dir)
        return data_dir

    def test_acceptance_1_explain_cnn_architecture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = self._seed_dl_library(Path(tmp))
            res = generate_diagram(
                "CNN Architecture",
                mode="GENERATE_ARCHITECTURE",
                subject="Deep Learning",
                save_artifacts=True,
                data_dir=data_dir,
            )
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["grounding_status"], "STRICT_GROUNDED")
            self.assertEqual(res["diagram_type"], "Neural Network Architecture")
            self.assertGreaterEqual(len(res["components"]), 4)
            self.assertIn("<svg", res["svg"])
            self.assertIn("flowchart", res["mermaid"])
            self.assertTrue(Path(res["artifacts"]["svg_path"]).exists())
            self.assertTrue(Path(res["artifacts"]["interactive_html_path"]).exists())
            self.assertEqual(res["sources"][0]["document"], "DL_Unit_3_CNN.pptx")

    def test_acceptance_2_draw_cnn_in_exam(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = self._seed_dl_library(Path(tmp))
            res = generate_diagram(
                "CNN Architecture",
                mode="EXAM_DIAGRAM",
                subject="Deep Learning",
                data_dir=data_dir,
            )
            self.assertEqual(res["status"], "ok")
            self.assertLessEqual(len(res["components"]), 6)
            self.assertGreaterEqual(len(res["drawing_steps"]), 3)

    def test_acceptance_3_and_6_missing_architecture_strict_vs_supplementary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = self._seed_dl_library(Path(tmp))
            # Strict mode must NOT fabricate RAG architecture
            strict_res = generate_diagram(
                "RAG architecture",
                mode="GENERATE_ARCHITECTURE",
                subject="Deep Learning",
                supplementary=False,
                data_dir=data_dir,
            )
            self.assertEqual(strict_res["status"], "NOT_FOUND")
            self.assertEqual(strict_res["grounding_status"], "STRICT_NOT_FOUND")

            # Supplementary mode generates with explicit label
            supp_res = generate_diagram(
                "RAG architecture",
                mode="GENERATE_ARCHITECTURE",
                subject="Deep Learning",
                supplementary=True,
                data_dir=data_dir,
            )
            self.assertEqual(supp_res["status"], "ok")
            self.assertTrue(supp_res["supplementary"])
            self.assertIn("SUPPLEMENTARY", supp_res["grounding_status"])
            self.assertIn("SUPPLEMENTARY", supp_res["svg"])

    def test_acceptance_4_search_and_explain_existing_diagram(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = self._seed_dl_library(Path(tmp))
            found = search_diagrams("CNN", subject="Deep Learning", data_dir=data_dir)
            self.assertEqual(found["count"], 1)
            self.assertEqual(found["diagrams"][0]["location"], "Slide 1")

            fetched = get_diagram("DL_Unit_3_CNN.pptx", 1, subject="Deep Learning", data_dir=data_dir)
            self.assertTrue(fetched["found"])
            self.assertEqual(len(fetched["diagrams"]), 1)

    def test_acceptance_5_gradient_descent_graph(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = self._seed_dl_library(Path(tmp))
            res = generate_diagram(
                "Gradient Descent",
                mode="GRAPH_MODE",
                subject="Deep Learning",
                data_dir=data_dir,
            )
            self.assertEqual(res["diagram_type"], "Mathematical Graph")
            self.assertEqual(res["status"], "ok")
            self.assertTrue(Path(res["rendered_output"]["rendered_path"]).exists())

    def test_acceptance_7_rendering_failure_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # 1) Invalid graph spec falls back gracefully
            bad_spec = {"title": "Broken", "nodes": [{"id": "a", "label": "A"}], "edges": [{"from": "a", "to": "missing"}]}
            val = validate_diagram_spec(bad_spec)
            self.assertFalse(val["valid"])
            fb = render_with_fallback(bad_spec)
            self.assertEqual(fb["status"], "invalid")
            self.assertIn("Broken", fb["fallback"])

            # 2) Simulated matplotlib failure falls back gracefully
            out = Path(tmp) / "fail.png"
            m_res = render_math_graph("gradient descent", out, force_fail=True)
            self.assertEqual(m_res["status"], "fallback")
            self.assertIn("could not be plotted", m_res["fallback"])

    def test_interactive_html_and_mcp_server(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = self._seed_dl_library(Path(tmp))

            # MCP initialize & tools/list
            init_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, data_dir=data_dir)
            self.assertIn("serverInfo", init_resp["result"])

            list_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, data_dir=data_dir)
            tool_names = {t["name"] for t in list_resp["result"]["tools"]}
            for expected in (
                "search_diagrams", "get_diagram", "explain_diagram", "get_diagram_components",
                "generate_architecture_diagram", "generate_flowchart", "generate_exam_diagram",
                "generate_uml_diagram", "generate_comparison_diagram", "get_diagram_drawing_steps",
                "get_topic_visuals",
            ):
                self.assertIn(expected, tool_names)

            # MCP tools/call
            call_resp = handle_jsonrpc_request(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "generate_exam_diagram",
                        "arguments": {"topic": "CNN Architecture", "subject": "Deep Learning"},
                    },
                },
                data_dir=data_dir,
            )
            self.assertFalse(call_resp["result"]["isError"])
            payload = json.loads(call_resp["result"]["content"][0]["text"])
            self.assertEqual(payload["source_document"], "DL_Unit_3_CNN.pptx")
            self.assertEqual(payload["source_grounding_status"], "STRICT_GROUNDED")

            # Interactive HTML check
            html_out = render_interactive_html(
                {"title": "Test", "nodes": [{"id": "a", "label": "A"}]},
                "<svg></svg>",
                "flowchart LR\nA[A]",
            )
            self.assertIn("Download SVG", html_out)
            self.assertIn("Copy Mermaid", html_out)


if __name__ == "__main__":
    unittest.main()
