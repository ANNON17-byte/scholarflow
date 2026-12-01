# Exam Preparation & Past Paper Intelligence

## 1. Past Paper Analysis (`scripts/past_paper_analyzer.py`)

Tier 2 materials (previous-year question papers, question banks, assignments) are indexed with `tier="exam"`.

Analysis extracts:
- Individual questions (numbered `Q1`, `1.`, `a)`, etc.)
- Marks (`[2M]`, `(5 marks)`, `10M`, etc.)
- Question type (`definition`, `short_answer`, `long_answer`, `numerical`, `algorithm`, `comparison`, `diagram`)
- Mapped syllabus unit & topic (matched against Tier 1 indexed topics)
- Topic occurrence counts and unit-wise distribution

## 2. Exam Prediction Safeguards

- **NEVER guarantee** that any question or topic will appear on an upcoming exam.
- **NEVER claim certainty** about exam paper content.
- Always distinguish:
  1. **Historical evidence** (exact counts from the supplied past papers)
  2. **Analysis** (patterns observed in those papers)
  3. **Speculation** (only if explicitly requested by the student)
- Always include the standard safeguard wording when presenting past-paper trends:
  > "These topics appeared frequently in the supplied previous-year papers and may deserve additional revision. This does not guarantee they will appear in the upcoming exam."

## 3. Formula Sheet Generator (`scripts/formula_extractor.py`)

- Scans Tier 1 materials for formulas/equations.
- Presents each formula with:
  - **Formula**
  - **Meaning of Symbols** (only as defined in the material; if symbol meanings are absent, state that)
  - **Explanation & Application** (from material)
  - **Source** (`Document, Unit, Slide/Page`)
- Never silently adds missing formulas under `SYLLABUS LOCK`.
