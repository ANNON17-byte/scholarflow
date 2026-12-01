# Revision, Progress, Flashcards & Study Planning

## 1. Topic Coverage Tracker

Every topic in a subject/unit is tracked in `data/progress.json` with one of five statuses:
- `NOT_STARTED`
- `LEARNING`
- `LEARNED`
- `NEEDS_REVISION`
- `MASTERED`

Tracked fields: `subject`, `unit`, `topic`, `status`, `confidence` (`Low` | `Medium` | `High`), `quiz_score`, `last_studied`, `attempts`, `mistakes`, `revision_history`.

Support natural-language updates via `scripts/progress_manager.py`:
- *"Mark ID3 as completed"* -> `LEARNED`
- *"Mark CNN as mastered"* -> `MASTERED`
- *"I need to revise GRU"* -> `NEEDS_REVISION`
- *"What topics are incomplete?"* -> filter `NOT_STARTED` / `LEARNING` / `NEEDS_REVISION`

## 2. Spaced Repetition (`scripts/revision_manager.py`)

Simple, transparent interval scheduling based on performance and confidence:
- Incorrect answer or `NEEDS_REVISION` or `Low` confidence -> review in **1 day** (or **same day** if exam is < 48h away).
- `LEARNING` or `Medium` confidence -> review in **2–3 days**.
- `LEARNED` + `High` confidence -> review in **5–7 days**.
- `MASTERED` -> review in **14 days**.

Priority order for *"What should I revise today?"*:
1. Overdue items marked `NEEDS_REVISION` or with recent mistakes
2. Low-confidence items
3. Overdue `LEARNING` / `LEARNED` items
4. `NOT_STARTED` items (if upcoming exam)

## 3. Flashcard System (`scripts/flashcard_manager.py`)

Each flashcard stores: `id`, `subject`, `unit`, `topic`, `card_type` (`definition` | `formula` | `algorithm` | `concept`), `question`, `answer`, `source`, `times_reviewed`, `times_wrong`, `last_reviewed`.

Support: *"Generate 20 flashcards for Unit 3"*, *"Quiz me using my flashcards"*, *"Show flashcards I got wrong"*.

## 4. Daily Study Planner & Last-Night Exam Mode (`scripts/study_planner.py`)

- **Daily Study Plan:** Uses exam date, subjects, available daily hours, remaining units, weak topics, and desired breaks. Prioritizes active recall and quizzes over passive re-reading. Never shames the student when a session is missed — simply re-balances remaining time.
- **Last-Night Exam Mode:** Triggered by prompts like *"My exam is tomorrow. I have 3 hours."* Generates realistic time-boxed blocks prioritizing:
  1. Unstudied topics (`NOT_STARTED`)
  2. Weak / `NEEDS_REVISION` topics
  3. High-frequency past-paper topics (with non-guarantee disclaimer)
  4. Key formulas, definitions, and quick self-quiz
