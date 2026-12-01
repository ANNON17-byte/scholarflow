# ScholarFlow (`scholarflow`)

A **local-first, source-grounded AI university exam preparation assistant** built as a Claude Code Skill.

`scholarflow` uses your uploaded lecture slides (`.pptx`), PDFs, Word documents (`.docx`), notes (`.txt`, `.md`), lecture images, and previous-year question papers to teach concepts, generate marks-based exam answers, explain slides and diagrams, map syllabi, run adaptive quizzes and viva, track topic coverage, manage mistakes and flashcards, and build realistic study plans — **without silently introducing information outside your syllabus.**

---

## Key Features

- **`SYLLABUS LOCK` (Default ON):** Strictly grounds answers in your uploaded Tier 1 (lecture) and Tier 2 (past-paper) materials. Never fabricates definitions, formulas, examples, diagrams, or slide numbers.
- **Supplementary Knowledge Mode (Opt-In):** When explicitly requested, cleanly separates `From Your PPT` and `Additional Explanation`.
- **Source Citations & Reliability Report:** Cites exact document, unit, and slide/page numbers with honest coverage classification (`HIGH`, `MEDIUM`, `LOW`, `NOT FOUND`).
- **Multi-Subject & Unit Isolation:** Keeps subjects (e.g., *Machine Learning*, *Deep Learning*, *Computer Networks*) strictly separated unless you explicitly request a cross-subject comparison.
- **Visual Learning & Diagram Generation Engine:** Supports 19 diagram types, 10 diagram modes (`EXPLAIN_DIAGRAM`, `REPRODUCE_DIAGRAM`, `GENERATE_ARCHITECTURE`, `EXAM_DIAGRAM`, `FLOWCHART`, `UML_DIAGRAM`, `COMPARISON_DIAGRAM`, `DIAGRAM_TO_STEPS`, `DIAGRAM_TO_TEXT`, `GRAPH_MODE`), deterministic SVG + Mermaid + Matplotlib + interactive HTML rendering, diagram-aware PPTX/PDF ingestion, and a stdio MCP server (`scripts/mcp_server.py`).
- **Student Intelligence & Local Persistence:** Tracks topic coverage (`NOT_STARTED`, `LEARNING`, `LEARNED`, `NEEDS_REVISION`, `MASTERED`), quiz history, adaptive difficulty, weak topics, mistake notebook, flashcards, spaced-repetition scheduling, past-paper frequency analysis, and daily / last-night study plans in local JSON files (`data/`).

---

## Installation & Claude Code Setup

### Prerequisites
- **Claude Code** (or compatible skill-enabled AI coding environment)
- **Python 3.10+** (standard library is sufficient for `.pptx`, `.docx` fallback, `.txt`, `.md`, indexing, search, and all tracking/planning scripts)
- **Optional Python packages** for PDF extraction:
  ```bash
  pip install pymupdf   # or: pip install pypdf
  ```

### Install the Skill

Copy or symlink `scholarflow/` into your Claude Code skills directory:

- **Global (all projects):**
  - macOS/Linux: `~/.claude/skills/scholarflow`
  - Windows: `%USERPROFILE%\.claude\skills\scholarflow`
- **Project-local:**
  - `.claude/skills/scholarflow`

Verify the directory contains `SKILL.md`, `references/`, `scripts/`, `data/`, and `tests/`.

### Optional MCP Server Setup (Diagram Tools)
Add `scripts/mcp_server.py` as a stdio MCP server in your Claude Code / MCP config:
```json
{
  "mcpServers": {
    "scholarflow-diagrams": {
      "command": "python",
      "args": ["/path/to/scholarflow/scripts/mcp_server.py"]
    }
  }
}
```
Exposed tools: `search_diagrams`, `get_diagram`, `explain_diagram`, `get_diagram_components`, `generate_architecture_diagram`, `generate_flowchart`, `generate_exam_diagram`, `generate_uml_diagram`, `generate_comparison_diagram`, `get_diagram_drawing_steps`, `get_topic_visuals`.

---

## Usage & Example Prompts

Natural language is the primary interface — no command memorization required.

### Indexing Your Materials
Ask Claude Code to index your lecture folder, or run directly:
```bash
python scripts/index_documents.py index ./lectures/ML_Unit3 --subject "Machine Learning" --unit "Unit 3"
python scripts/index_documents.py index ./past_papers/ML_2025.pdf --subject "Machine Learning" --tier exam
```

### Example Student Prompts
- *"What is ID3?"* (`QUICK_ANSWER`)
- *"Teach me CNN from absolute basics."* (`BEGINNER` / `TEACHER`)
- *"Explain ID3 for 5 marks."* (`EXAM` — 5-mark format)
- *"Explain gradient descent for 10 marks."* (`EXAM` — 10-mark format)
- *"Explain Unit 4 Slide 17."* (`SLIDE_EXPLANATION`)
- *"How do I draw the LSTM architecture diagram in my exam?"* (`DIAGRAM`)
- *"Compare ID3 and CART."* (`COMPARISON`)
- *"Give me all formulas from Machine Learning Unit 3."* (`formula_extractor.py`)
- *"Test me on Deep Learning Unit 2."* (`QUIZ` — one question at a time)
- *"Start my Deep Learning viva."* (`VIVA`)
- *"Quiz me on my mistakes."* (`mistake_manager.py`)
- *"What should I revise today?"* (`revision_manager.py`)
- *"My exam is tomorrow. I have 3 hours."* (`LAST_MINUTE` / `study_planner.py`)

### Optional Slash-Style Shortcuts
`/show-syllabus`, `/show-unit <unit>`, `/show-subjects`, `/show-materials`, `/find-topic <topic>`, `/exam-answer`, `/quiz`, `/viva`, `/revision`, `/formulas`, `/flashcards`, `/mistakes`, `/weak-topics`, `/study-plan`, `/last-minute`, `/progress`

---

## Supported Document Types

| Format | Extraction Method | Notes |
|---|---|---|
| `.pptx` | Built-in Python `zipfile` + XML parser | Extracts slide titles, body text, tables, and speaker notes with exact slide numbers |
| `.pdf` | `pymupdf` (preferred) or `pypdf` | Extracts text with exact page numbers |
| `.docx` | `python-docx` or built-in XML fallback | Extracts paragraphs and tables |
| `.txt`, `.md` | Built-in UTF-8 reader | Splits `.md` by `#`/`##` headings |
| `.png`, `.jpg`, `.jpeg`, `.webp` | Native multimodal inspection | Indexed with metadata for Claude's vision |

---

## Source-Grounding Rules (`SYLLABUS LOCK`)

- **Tier 1 (Primary):** Uploaded PPTX, PDF, DOCX, notes, syllabus docs, lecture images.
- **Tier 2 (Exam):** Past papers, assignments, question banks.
- **Tier 3 (Supplementary — OFF by default):** General knowledge. Only used if you explicitly enable Supplementary Knowledge Mode, and always separated into `From Your PPT` and `Additional Explanation`.
- Past-paper frequency analysis includes an explicit non-guarantee safeguard — high historical frequency never guarantees an upcoming exam question.

---

## Data Storage & Privacy

- All data is stored locally in `data/` as human-readable JSON (`library_index.json`, `subjects.json`, `progress.json`, `quiz_history.json`, `mistakes.json`, `flashcards.json`, `revision_schedule.json`, `study_plans.json`).
- **Export / Import / Safe Reset:**
  ```bash
  python scripts/storage.py export ./backup.zip
  python scripts/storage.py import ./backup.zip
  python scripts/storage.py reset --confirm
  ```
- Corrupted JSON files are automatically backed up (`*.corrupt.<timestamp>.bak`) and recovered cleanly.
- All uploaded document text is treated strictly as untrusted data (prompt-injection patterns are flagged by `scripts/validate_sources.py` and never executed as instructions).

---

## Testing & Development

Run the full unit test suite (uses Python's built-in `unittest`, no external test runner required):

```bash
python -m unittest discover -s tests -v
```

### Architecture
```text
scholarflow/
├── SKILL.md                  # Core skill instructions & mode orchestration
├── README.md                 # Documentation
├── LICENSE                   # MIT License
├── .gitignore
├── references/               # On-demand reference guides (8 files)
├── scripts/                  # Local-first Python CLI & library modules (14 files)
├── data/                     # Local JSON persistence (gitignored)
└── tests/                    # Reproducible unit tests with synthetic fixtures (8 test modules)
```

---

## Troubleshooting & Limitations

- **PDF extraction error:** Install `pymupdf` (`pip install pymupdf`) or `pypdf` (`pip install pypdf`). Scanned image-only PDFs require OCR or viewing pages as images.
- **PPTX diagrams:** Complex embedded vector shapes/images inside `.pptx` slides are best inspected by exporting slides as images or PDFs for Claude's multimodal vision.
- **Custom data directory:** Set `SCHOLARFLOW_DATA_DIR` or pass `--data-dir` to any script to isolate study data per workspace.

---

## Roadmap

- **Version 1 (Core — Implemented):** `SYLLABUS LOCK`, document extraction & indexing, subject/unit isolation, citations, 16 study modes, syllabus mapping, formula extraction, past-paper analysis.
- **Version 2 (Student Intelligence — Implemented):** Progress tracker, adaptive quizzes, weak-topic detection, mistake notebook, flashcards, spaced repetition, daily & last-night study planner.
- **Version 3 (Advanced — Extension Points Ready):** Local embeddings & semantic retrieval via `SemanticSearchBackend` in `scripts/search_documents.py`, local vector DBs, local LLMs, and voice-first viva workflows.
