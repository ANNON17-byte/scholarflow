# Visual Learning & Diagram Generation Engine

## 1. Supported Diagram Types (19 Categories)

Auto-detect the best diagram type from the topic and prompt:
1. System Architecture Diagram
2. AI/ML/DL Model Architecture
3. Neural Network Architecture
4. Flowchart
5. Algorithm Flow Diagram
6. Block Diagram
7. Data Flow Diagram (DFD)
8. UML Class Diagram
9. UML Sequence Diagram
10. UML Use-Case Diagram
11. UML Activity Diagram
12. ER Diagram
13. Network Diagram
14. Process Diagram
15. Pipeline Diagram
16. Comparison Diagram
17. Mathematical Graph
18. Decision Tree
19. Training and Inference Pipeline

## 2. Diagram Generation Modes (10 Modes)

- `EXPLAIN_DIAGRAM`: Explain an existing diagram from uploaded material component by component.
- `REPRODUCE_DIAGRAM`: Recreate a diagram from the uploaded PPT/PDF as faithfully as possible.
- `GENERATE_ARCHITECTURE`: Generate a technical architecture diagram for a topic.
- `EXAM_DIAGRAM`: Create a simplified, neat, hand-drawable diagram (target ~1–3 minutes on paper) with drawing sequence and component summaries.
- `FLOWCHART`: Create flowcharts for algorithms, processes, and workflows.
- `UML_DIAGRAM`: Generate UML Class, Sequence, Use-Case, or Activity diagrams.
- `COMPARISON_DIAGRAM`: Visually compare two or more concepts.
- `DIAGRAM_TO_STEPS`: Explain how to draw a diagram step by step.
- `DIAGRAM_TO_TEXT`: Convert an existing diagram into structured text.
- `GRAPH_MODE`: Plot mathematical graphs, loss curves, and activation functions via Matplotlib.

## 3. Source-Grounding Rules

- **Strict PPT Mode (Default):**
  - Always search uploaded materials first (`scripts/diagram_engine.py search` / `generate`).
  - Only include components, layers, labels, and edges supported by the source.
  - Never silently replace a lecture architecture with general knowledge.
  - If partial, generate only the supported portion and list what is missing.
  - If absent, state clearly that no diagram/architecture is present in the uploaded material.
- **Supplementary Knowledge Mode:**
  - Only when explicitly enabled by the student (`--supplementary`).
  - Label clearly as `SUPPLEMENTARY — NOT PRESENT IN UPLOADED MATERIAL`.
  - Never claim supplementary diagrams came from the student's PPT.

## 4. Rendering & Quality Validation

- **Renderers:** Mermaid (`to_mermaid`), scalable SVG (`to_svg`), Matplotlib (`render_math_graph`), interactive HTML viewer (`render_interactive_html` with zoom, fullscreen, SVG download, Mermaid copy), and structured text fallback (`to_text_fallback`).
- **Validation:** Every generated diagram is checked for valid nodes, valid edge endpoints, readable labels, Mermaid syntax, and real source citations. Rendering failures fall back gracefully without failing the tutor response.

## 5. Automatic Diagram Suggestions

Proactively offer or include a diagram when it improves learning (and is supported by the source or Supplementary Mode):
- **5-mark / 10-mark exam answers** -> include a relevant diagram when supported.
- *"Explain CNN"* -> CNN architecture diagram.
- *"Explain RAG"* -> RAG architecture & data flow.
- *"Explain gradient descent"* -> optimization curve (`GRAPH_MODE`) if supported.
- *"Explain ID3"* -> Decision tree diagram if supported.
- *"Explain client-server architecture"* -> Block diagram.
- *"Explain algorithm working"* -> Flowchart.

Do not generate unnecessary diagrams for simple one-line definitions.
