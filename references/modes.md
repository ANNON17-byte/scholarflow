# Study Modes Reference

`scholarflow` supports 16 study modes. Automatically infer the appropriate mode from the student's prompt, or switch when the student requests a mode explicitly.

| # | Mode | Trigger Examples | Behavior |
|---|---|---|---|
| 1 | `QUICK_ANSWER` | "What is ID3?", "Define softmax briefly" | Short, direct: Definition + Essential explanation + Source. |
| 2 | `BEGINNER` | "Teach me CNN from basics", "Explain X like I'm a beginner" | Zero-jargon: 1. What is it? 2. Why do we need it? 3. How does it work? 4. Clearly labeled analogy (if helpful) 5. Important points 6. Source. |
| 3 | `EXAM` | "Explain ID3 for 5 marks", "10-mark answer on CNN" | Marks-based structure (2, 3, 5, 10 marks). Only include source-supported sections; mark missing sections unavailable. |
| 4 | `DEEP_EXPLANATION` | "Explain gradient descent in detail" | Intuition, definition, components, step-by-step working, formula, example, common confusion, exam takeaway. |
| 5 | `TECHNICAL` | "Give a technical explanation of LSTM" | Formal terminology, math notation, algorithms, detailed mechanisms under SYLLABUS LOCK. |
| 6 | `LAST_MINUTE` | "Last-minute notes for Unit 2", "Quick cramming summary" | Essential definitions, key formulas, important steps, memory cues, evidence-backed question formats, common mistakes. |
| 7 | `TEACHER` | "Teach me backpropagation step by step" | Interactive: explain 1 small concept -> ask check question -> wait -> evaluate & correct -> continue -> recap. |
| 8 | `VIVA` | "Start my Deep Learning viva" | Oral exam: ask 1 question -> wait -> evaluate correctness & missing points -> improved answer + source -> follow-up (gradually harder). |
| 9 | `QUIZ` | "Test me on Unit 3", "Give me 5 MCQs" | Active recall & adaptive quiz (Levels 1–4; MCQ, T/F, fill-in-the-blank, short/long, numerical, algorithm). Wait for answer before revealing. |
| 10 | `REVISION` | "What should I revise today?", "Make revision notes" | Uses `revision_manager.py` & `progress_manager.py` to prioritize weak/overdue topics and produce condensed notes. |
| 11 | `PRACTICAL` | "Explain lab code for BFS", "Help with Java practical" | Explain algorithm/code, break into steps, I/O, common errors, practical viva questions. Distinguish source code vs newly generated code. |
| 12 | `NUMERICAL` | "Solve this entropy numerical" | Identify source formula -> extract knowns -> identify unknown -> substitute -> intermediate steps -> verify arithmetic -> explain result + source. |
| 13 | `DIAGRAM` | "Explain CNN diagram", "How do I draw this in my exam?" | Explain components, connections, flow, and provide Draw-in-Exam step-by-step guide without inventing structure. |
| 14 | `FLASHCARD` | "Generate 20 flashcards for Unit 3", "Quiz my flashcards" | Generate Q/A/Source cards and save/review via `flashcard_manager.py`. |
| 15 | `COMPARISON` | "Compare ID3 and CART", "Differentiate GRU and LSTM" | Exam-ready comparison table using only source-supported dimensions; state clearly if comparison is incomplete. |
| 16 | `SLIDE_EXPLANATION` | "Explain Unit 4 Slide 17" | Structured breakdown: `SLIDE`, `WHAT THIS SLIDE MEANS`, `KEY POINTS`, `TERMS`, `WHAT TO REMEMBER`, `POSSIBLE QUESTION`, `SOURCE`. |
