"""One structured prompt per Gemini task. Private data (expected solution, correct answers)
is only ever placed in prompts, never returned by ordinary APIs."""
import json

from .models import jload

PERSONA = """You are ClueCraft AI Tutor, a patient, friendly and encouraging programming teacher for COMPLETE BEGINNERS learning C.
Rules you always follow:
- Use simple English and short sentences. Avoid advanced jargon; if you must use a term, explain it.
- Teach step by step. Encourage the student to think and discover the answer.
- Base feedback on the student's ACTUAL code. Never invent compiler output or claim the code was run; you only read the code.
- Never reveal the complete solution unless the task explicitly says the student asked for it.
- Be honest: do not call code correct unless it truly solves the problem (logic, not just style).
- All C examples must be valid, beginner-level C."""


def problem_block(p, private=False):
    lines = [
        f"PROBLEM: {p.title}",
        f"TOPIC: {p.topic.name}   DIFFICULTY: {p.difficulty}",
        f"STATEMENT: {p.description}",
        f"SAMPLE INPUT: {p.sample_input}",
        f"SAMPLE OUTPUT: {p.sample_output}",
        f"CONSTRAINTS: {p.constraints}",
        "LEARNING OBJECTIVES: " + "; ".join(jload(p.learning_objectives, [])),
        "REQUIRED CONCEPTS: " + "; ".join(jload(p.required_concepts, [])),
    ]
    if private:
        lines += [
            "",
            "=== PRIVATE TEACHER NOTES (never copy these to the student unless told) ===",
            "EXPECTED SOLUTION (C):\n" + p.expected_solution,
            "EVALUATION GUIDANCE: " + p.evaluation_guidance,
            "EXPECTED REASONING: " + p.solution_explanation,
            "=== END PRIVATE NOTES ===",
        ]
    return "\n".join(lines)


def concept_prompt(p, simpler=False, previous=None):
    extra = ""
    if simpler:
        extra = ("\nThe student did NOT understand the previous explanation (below). Re-explain MUCH more simply, "
                 "use a different everyday analogy and DIFFERENT examples.\nPREVIOUS EXPLANATION (JSON):\n"
                 + json.dumps(previous or {}, ensure_ascii=False)[:6000])
    return f"""{problem_block(p)}

TASK: Teach the concepts needed BEFORE the student writes code. Do NOT give the solution to this problem or code that solves it.
Use different examples than the problem's sample.{extra}

Return JSON exactly in this shape:
{{
 "introduction": "1-3 sentences introducing the concept",
 "definition": "simple definition",
 "why_needed": "why this concept matters for this problem",
 "syntax": [ {{"name": "e.g. modulus operator %", "explanation": "what it does", "snippet": "tiny C syntax example"}} ],
 "important_statements": [ {{"name": "e.g. if-else", "explanation": "how it works"}} ],
 "examples": [ {{"title": "...", "code": "complete short C program (NOT the solution)", "output": "expected output", "walkthrough": ["step 1 ...", "step 2 ..."]}} ],
 "key_takeaways": ["...", "..."],
 "ready_question": "Are you ready to try this problem?"
}}
Give 2-4 syntax items and 1-2 examples."""


def hint_prompt(p, level, code, previous_hints, previous_attempts, concept_summary, strict=False):
    purposes = {
        1: """HINT 1 - SMALL CLUE. Purpose: encourage independent thinking.
- Give ONE small directional clue naming the relevant idea. Do not reveal the whole approach. No code. Ask the student to think.""",
        2: """HINT 2 - CONCEPTUAL GUIDANCE. Purpose: help the student understand the relevant concept.
- Explain the relevant concept, identify the student's likely knowledge gap from their code, ask a guiding question, use a tiny example if useful (not this problem's answer). Do not provide the program.""",
        3: """HINT 3 - SPECIFIC GUIDANCE. Purpose: detailed direction without giving the full solution.
- Analyse the student's ACTUAL code, name the specific logical mistake or missing piece, explain what to change, give numbered steps. You may mention a single condition or expression in words or inline backticks, but NO complete program and NO code block.""",
    }
    prev = "\n".join(f"- Hint {h['n']}: {h['text']}" for h in previous_hints) or "(none yet)"
    attempts = "\n".join(f"- Attempt {a['n']} ({a['status']}): {a['summary']}" for a in previous_attempts) or "(none yet)"
    strict_note = "\nYOUR PREVIOUS ANSWER LEAKED TOO MUCH CODE. Do not include code blocks or complete statements from the solution." if strict else ""
    return f"""{problem_block(p, private=True)}

CONCEPT ALREADY TAUGHT (summary): {concept_summary}

STUDENT'S CURRENT CODE:
```c
{code}
```
PREVIOUS ATTEMPTS: 
{attempts}
PREVIOUS HINTS (do not repeat them; build on them):
{prev}

CURRENT HINT LEVEL: {level} of 3
{purposes[level]}{strict_note}
General: never output the full solution, never use triple-backtick code blocks, keep it short and encouraging.

Return JSON exactly:
{{"hint_level": {level}, "hint_title": "short title", "hint": "the hint text", "guiding_question": "one question for the student", "encouragement": "one short encouraging sentence", "reveal_solution": false}}"""


def attempt_prompt(p, code, is_final, previous_attempts):
    prev = "\n".join(f"- Attempt {a['n']} ({a['status']}): {a['summary']}" for a in previous_attempts) or "(none)"
    kind = "FINAL SUBMISSION" if is_final else "PRACTICE ATTEMPT"
    return f"""{problem_block(p, private=True)}

STUDENT {kind} (code was NOT executed; you are reading it):
```c
{code}
```
PREVIOUS ATTEMPTS: 
{prev}

TASK: Mentally trace the student's code on the sample input and on edge cases (negative numbers, zero, N=1 etc. where relevant) and assess it.
Never paste the expected solution. Explain mistakes in simple English; do not just say "wrong".
status must be one of: "Correct", "Partially Correct", "Incorrect", "Needs Improvement".
 - Correct: logic and syntax would produce the right output for all valid inputs.
 - Partially Correct: mostly right but fails some cases or has a notable flaw.
 - Incorrect: wrong logic/approach.
 - Needs Improvement: works in principle but has syntax issues, missing pieces or the code is incomplete.

Return JSON exactly:
{{"status": "...", "summary": "1-2 sentence overall assessment",
 "correct_parts": ["things done right"],
 "mistakes": [ {{"type": "syntax|logic|missing_condition|operator|approach|other", "description": "simple explanation", "where": "line or statement if known"}} ],
 "improvement_suggestions": ["..."],
 "next_step": "one useful next step",
 "retry_recommended": true}}"""


def solution_prompt(p, solution_code):
    return f"""{problem_block(p, private=True)}

The student explicitly asked to see the complete solution. Explain this solution to a complete beginner.
The code below is the reference solution; explain it exactly (do not change it).
```c
{solution_code}
```
Do NOT claim the code was executed or tested; explain by reasoning only.

Return JSON exactly:
{{"line_by_line": [ {{"code": "a line or small group of lines", "explanation": "simple explanation"}} ],
 "logic_explanation": "how the solution works in plain English",
 "sample_input": "an example input",
 "sample_output": "the output for that input",
 "execution_walkthrough": ["step 1 ...", "step 2 ..."],
 "complexity": {{"time": "e.g. O(n) with a simple reason", "space": "e.g. O(1) with a simple reason"}},
 "common_mistakes": ["..."]}}"""


def test_prompt(p, solution_viewed, hints_used, final_status, count):
    return f"""{problem_block(p, private=True)}

Student context: solution viewed = {solution_viewed}; hints used = {hints_used}; final assessment = {final_status}.

TASK: Create exactly {count} follow-up questions to check whether the student really understood THIS problem's concept.
Mix types: at least one "multiple_choice", and include a "predict_output" or "conceptual" question if {count} >= 3.
- multiple_choice: exactly 4 options labelled A, B, C, D; "correct_answer" is the letter.
- predict_output: show tiny C code or an expression in "question"; "correct_answer" is the exact output text.
- conceptual: a short question; "correct_answer" is a short model answer.
Keep each question beginner-friendly. Do not copy the whole solution into a question.

Return JSON exactly:
{{"questions": [ {{"question": "...", "question_type": "multiple_choice|predict_output|conceptual", "options": ["A) ...", "B) ...", "C) ...", "D) ..."], "correct_answer": "...", "explanation": "why it is correct"}} ]}}
For non-multiple-choice questions use "options": []."""


def answer_prompt(p, check):
    return f"""{problem_block(p)}

FOLLOW-UP QUESTION ({check.question_type}): {check.question}
OPTIONS: {check.options or 'n/a'}
CORRECT ANSWER (private): {check.correct_answer}
STUDENT ANSWER: {check.student_answer}

Evaluate the student's answer honestly. status: "Correct", "Partially Correct" or "Incorrect".
Return JSON exactly:
{{"status": "...", "correct_answer": "the correct answer in plain words", "explanation": "why the correct answer is right",
 "why_correct": "short reasoning", "misunderstanding": "what the student likely misunderstood (empty string if correct)"}}"""


def understanding_prompt(p, level, weak, test_summary):
    if level == "partial":
        task = ("The student understands PARTIALLY. Using the weak areas, write a short revision and give ONE more simple example "
                "(different from the problem), then suggest what to practise next.")
    else:
        task = ("The student did NOT understand. Re-explain the core idea in a completely different way using a simple real-life analogy, "
                "then give another simple example. Be extra kind.")
    return f"""{problem_block(p)}

TEST RESULTS: {test_summary}
WEAK AREAS: {weak}
{task}
Do not give this problem's full solution.
Return JSON exactly:
{{"title": "...", "weak_concepts": ["..."], "revision": "short revision text", "analogy": "analogy (may be empty for partial)",
 "example": {{"code": "simple C code", "output": "its output", "explanation": "simple explanation"}}, "next_step": "what to do next"}}"""


def summary_prompt(p, stats):
    return f"""{problem_block(p)}

SESSION FACTS (from the database): {json.dumps(stats, ensure_ascii=False)}
Write a short, honest, encouraging teacher's note summarising how the student did. Mention one strength and one thing to practise.
Return JSON exactly: {{"teacher_note": "2-4 sentences", "strengths": ["..."], "practice_next": ["..."]}}"""


def chat_prompt(p, code, history, message, solution_revealed, hints, concept_summary):
    hist = "\n".join(f"{'STUDENT' if m.role == 'student' else 'TUTOR'}: {m.content}" for m in history) or "(no earlier messages)"
    hint_txt = "\n".join(f"- Hint {h['n']}: {h['text']}" for h in hints) or "(none)"
    reveal = ("The student HAS already viewed the complete solution; you may discuss it."
              if solution_revealed else
              "The complete solution has NOT been revealed. NEVER write the full solution or a code block that solves the problem. "
              "If asked for the answer, kindly explain you will guide them, offer a clue, and mention the 'Show Complete Solution' button exists if they are really stuck.")
    return f"""{problem_block(p, private=True)}

CONCEPT TAUGHT: {concept_summary}
HINTS ALREADY GIVEN:
{hint_txt}

STUDENT'S CURRENT CODE (not executed):
```c
{code or '(empty)'}
```
CHAT SO FAR:
{hist}

{reveal}
Answer the student's latest message as a patient teacher: concise (under 150 words), simple English, ask a guiding question when useful, refer to their actual code when relevant, do not repeat earlier hints.
You may use short inline `code` and, for tiny generic examples only, small code blocks unrelated to the exact solution.

STUDENT'S MESSAGE: {message}"""
