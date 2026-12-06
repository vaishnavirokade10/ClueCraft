"""Business logic. FastAPI route handlers stay thin; the BACKEND controls the learning workflow.
Gemini generates teaching content; it never decides hint levels, stages or solution access."""
import json
import re
from collections import defaultdict

import httpx
from fastapi import HTTPException
from sqlalchemy import func

from . import gemini, prompts
from .config import settings
from .models import (AnonymousSession, Attempt, ChatMessage, Hint, LearningSession, Problem,
                     Progress, Topic, UnderstandingCheck, jdump, jload, utcnow)

STATUSES = ["Correct", "Partially Correct", "Incorrect", "Needs Improvement"]
EVAL = ["Correct", "Partially Correct", "Incorrect"]
TEST_QUESTIONS = 3


def err(status, msg):
    return HTTPException(status_code=status, detail=msg)


# ------------------------------------------------------------------ helpers
def _norm(s):
    return re.sub(r"\s+", "", s or "")


def leaks_solution(text, problem):
    """True if text reproduces code blocks / several distinctive lines of the private solution."""
    if "```" in (text or ""):
        return True
    lines = [_norm(l) for l in problem.expected_solution.splitlines()]
    distinctive = [l for l in lines if len(l) >= 14 and not l.startswith("#include")]
    t = _norm(text)
    hits = sum(1 for l in distinctive if l in t)
    return hits >= 2


def concept_summary(ls):
    c = jload(ls.concept_explanation, {}) or {}
    return (c.get("definition") or c.get("introduction") or "(concept explanation not generated)")[:600]


def touch(db, anon):
    anon.last_active_at = utcnow()
    db.commit()


def problem_public(p, full=True):
    d = {"id": p.id, "title": p.title, "topic": p.topic.name, "topic_id": p.topic_id,
         "difficulty": p.difficulty, "short_description": p.short_description}
    if full:
        d.update({"description": p.description, "sample_input": p.sample_input,
                  "sample_output": p.sample_output, "constraints": p.constraints,
                  "learning_objectives": jload(p.learning_objectives, []),
                  "required_concepts": jload(p.required_concepts, []),
                  "starter_code": p.starter_code})
    return d  # NOTE: expected_solution / evaluation_guidance / solution_explanation are never included


def get_owned_session(db, session_id, anon):
    ls = db.query(LearningSession).filter(LearningSession.id == session_id).first()
    if not ls or ls.anonymous_session_id != anon.id:
        raise err(404, "Learning session not found.")
    return ls


def attempts_context(ls):
    out = []
    for a in ls.attempts[-4:]:
        fb = jload(a.ai_feedback, {}) or {}
        out.append({"n": a.attempt_number, "status": a.assessment_status or "?", "summary": fb.get("summary", "")[:200]})
    return out


def hints_context(ls):
    return [{"n": h.hint_number, "text": (jload(h.hint_content, {}) or {}).get("hint", "")} for h in ls.hints]


def can_take_test(ls):
    return ls.solution_revealed or any(a.is_final for a in ls.attempts)


# ------------------------------------------------------------------ views
def attempt_view(a):
    return {"id": a.id, "attempt_number": a.attempt_number, "code": a.student_submission,
            "feedback": jload(a.ai_feedback, None), "status": a.assessment_status,
            "is_final": a.is_final, "created_at": a.created_at.isoformat()}


def hint_view(h):
    return {"hint_number": h.hint_number, "content": jload(h.hint_content, {}), "created_at": h.created_at.isoformat()}


def check_view(c):
    answered = c.student_answer is not None
    d = {"id": c.id, "question_number": c.question_number, "question": c.question,
         "question_type": c.question_type, "options": jload(c.options, []), "answered": answered}
    if answered:  # correct answers stay private until the student has answered
        d.update({"student_answer": c.student_answer, "status": c.evaluation_status,
                  "feedback": jload(c.ai_feedback, {}), "correct_answer": c.correct_answer})
    return d


def session_view(db, ls, include_chat=True):
    view = {
        "id": ls.id, "problem": problem_public(ls.problem), "stage": ls.current_stage,
        "concept": jload(ls.concept_explanation, None),
        "hints_used": ls.hints_used, "hints_remaining": max(0, settings.MAX_HINTS - ls.hints_used),
        "total_attempts": ls.total_attempts, "final_status": ls.final_status,
        "test_score": ls.test_score, "understanding_status": ls.understanding_status,
        "understanding_followup": jload(ls.understanding_followup, None),
        "solution_revealed": ls.solution_revealed,
        "solution": jload(ls.solution_json, None) if ls.solution_revealed else None,
        "can_take_test": can_take_test(ls),
        "attempts": [attempt_view(a) for a in ls.attempts],
        "hints": [hint_view(h) for h in ls.hints],
        "checks": [check_view(c) for c in ls.checks],
        "summary": jload(ls.summary_json, None),
        "started_at": ls.started_at.isoformat(),
        "completed_at": ls.completed_at.isoformat() if ls.completed_at else None,
    }
    if include_chat:
        view["chat"] = [{"role": m.role, "content": m.content, "created_at": m.created_at.isoformat()} for m in ls.messages]
    return view


# ------------------------------------------------------------------ topics / problems
def list_topics(db, anon=None):
    done = set()
    if anon:
        done = {r.problem_id for r in db.query(Progress).filter(Progress.anonymous_session_id == anon.id, Progress.is_completed.is_(True))}
    out = []
    for t in db.query(Topic).order_by(Topic.sort_order).all():
        ids = [p.id for p in t.problems]
        out.append({"id": t.id, "name": t.name, "description": t.description,
                    "problem_count": len(ids), "completed_count": len([i for i in ids if i in done])})
    return out


def list_problems(db, anon=None, topic_id=None):
    done, started = set(), set()
    if anon:
        for r in db.query(Progress).filter(Progress.anonymous_session_id == anon.id):
            (done if r.is_completed else started).add(r.problem_id)
    q = db.query(Problem).order_by(Problem.sort_order)
    if topic_id:
        q = q.filter(Problem.topic_id == topic_id)
    out = []
    for p in q.all():
        d = problem_public(p, full=False)
        d["status"] = "completed" if p.id in done else ("in_progress" if p.id in started else "not_started")
        out.append(d)
    return out


# ------------------------------------------------------------------ learning sessions
def start_session(db, anon, problem_id, force_new=False):
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    if not problem:
        raise err(404, "Problem not found.")
    if not force_new:
        existing = (db.query(LearningSession)
                    .filter(LearningSession.anonymous_session_id == anon.id, LearningSession.problem_id == problem_id,
                            LearningSession.current_stage != "completed")
                    .order_by(LearningSession.id.desc()).first())
        if existing:
            return existing
    ls = LearningSession(anonymous_session_id=anon.id, problem_id=problem_id, current_stage="concept")
    db.add(ls)
    prog = db.query(Progress).filter_by(anonymous_session_id=anon.id, problem_id=problem_id).first()
    if not prog:
        db.add(Progress(anonymous_session_id=anon.id, problem_id=problem_id))
    db.commit()
    db.refresh(ls)
    return ls


def update_progress(db, ls):
    sessions = db.query(LearningSession).filter_by(anonymous_session_id=ls.anonymous_session_id, problem_id=ls.problem_id).all()
    prog = db.query(Progress).filter_by(anonymous_session_id=ls.anonymous_session_id, problem_id=ls.problem_id).first()
    if not prog:
        prog = Progress(anonymous_session_id=ls.anonymous_session_id, problem_id=ls.problem_id)
        db.add(prog)
    prog.attempts_count = sum(s.total_attempts for s in sessions)
    prog.hints_count = sum(s.hints_used for s in sessions)
    scores = [s.test_score for s in sessions if s.test_score is not None]
    prog.test_score = max(scores) if scores else None
    ranks = {"understood": 3, "partial": 2, "not_understood": 1}
    best = max((s.understanding_status for s in sessions if s.understanding_status), key=lambda x: ranks.get(x, 0), default=None)
    prog.understanding_status = best
    completed = any(s.final_status == "Correct" or s.understanding_status == "understood" for s in sessions)
    if completed and not prog.is_completed:
        prog.completed_at = utcnow()
    prog.is_completed = completed
    db.commit()


# ------------------------------------------------------------------ concept
def generate_concept(db, ls, simpler=False):
    if ls.concept_explanation and not simpler:
        return jload(ls.concept_explanation)
    prev = jload(ls.concept_explanation, None)
    data = gemini.generate(prompts.PERSONA, prompts.concept_prompt(ls.problem, simpler, prev), temperature=0.6)
    if not isinstance(data, dict) or not data.get("introduction") or not data.get("examples"):
        raise gemini.GeminiError("Gemini returned an incomplete concept explanation. Please try again.", 502, "gemini_invalid")
    data.setdefault("syntax", []); data.setdefault("important_statements", []); data.setdefault("key_takeaways", [])
    data["ready_question"] = "Are you ready to try this problem?"
    ls.concept_explanation = jdump(data)
    db.commit()
    return data


def confirm_ready(db, ls):
    if not ls.concept_explanation:
        raise err(409, "Read the concept explanation first.")
    if ls.current_stage == "concept":
        ls.current_stage = "coding"
        db.commit()
    return ls


# ------------------------------------------------------------------ hints
def _valid_hint(data, level):
    if not isinstance(data, dict):
        return False
    try:
        lvl = int(data.get("hint_level"))
    except (TypeError, ValueError):
        return False
    return lvl == level and isinstance(data.get("hint"), str) and data["hint"].strip() and not data.get("reveal_solution")


def request_hint(db, ls, code):
    if ls.current_stage != "coding":
        raise err(409, "Hints are available while you are coding.")
    if ls.hints_used >= settings.MAX_HINTS:
        raise err(409, "You have used all 3 hints. Submit your code, ask the tutor a question, or view the complete solution.")
    level = ls.hints_used + 1  # the backend alone decides the level
    data = None
    for strict in (False, True):
        cand = gemini.generate(prompts.PERSONA, prompts.hint_prompt(
            ls.problem, level, code or "(student has not written code yet)", hints_context(ls),
            attempts_context(ls), concept_summary(ls), strict=strict), temperature=0.5)
        text = " ".join(str(cand.get(k, "")) for k in ("hint", "guiding_question")) if isinstance(cand, dict) else ""
        if _valid_hint(cand, level) and not leaks_solution(text, ls.problem):
            data = cand
            break
    if data is None:
        raise gemini.GeminiError("The hint did not pass validation. Please request it again.", 502, "hint_invalid")
    clean = {"hint_level": level, "hint_title": str(data.get("hint_title", f"Hint {level}"))[:120],
             "hint": data["hint"].strip(), "guiding_question": str(data.get("guiding_question", "")).strip(),
             "encouragement": str(data.get("encouragement", "")).strip(), "reveal_solution": False}
    last = ls.attempts[-1] if ls.attempts else None
    hint = Hint(learning_session_id=ls.id, attempt_id=(last.id if last and last.student_submission == code else None),
                hint_number=level, hint_content=jdump(clean), student_code=code or "")
    db.add(hint)
    ls.hints_used = level
    db.commit()
    update_progress(db, ls)
    return {"hint": hint_view(hint), "hints_used": ls.hints_used, "hints_remaining": settings.MAX_HINTS - ls.hints_used}


# ------------------------------------------------------------------ attempts
def _list(x):
    return [str(i) for i in x] if isinstance(x, list) else []


def submit_attempt(db, ls, code, is_final):
    if ls.current_stage != "coding":
        raise err(409, "Attempts can be submitted while you are coding.")
    if not code.strip():
        raise err(422, "Your code is empty.")
    data = None
    for _ in range(2):
        cand = gemini.generate(prompts.PERSONA, prompts.attempt_prompt(ls.problem, code, is_final, attempts_context(ls)), temperature=0.2)
        if isinstance(cand, dict) and cand.get("status") in STATUSES and cand.get("summary"):
            data = cand
            break
    if data is None:
        raise gemini.GeminiError("Gemini returned an invalid assessment. Please submit again.", 502, "assessment_invalid")
    fb = {"status": data["status"], "summary": str(data["summary"]),
          "correct_parts": _list(data.get("correct_parts")),
          "mistakes": [m if isinstance(m, dict) else {"type": "other", "description": str(m), "where": ""} for m in (data.get("mistakes") or [])],
          "improvement_suggestions": _list(data.get("improvement_suggestions")),
          "next_step": str(data.get("next_step", "")), "retry_recommended": bool(data.get("retry_recommended", data["status"] != "Correct")),
          "analysis_type": "AI code review (code was not compiled or executed)"}
    if leaks_solution(json.dumps(fb), ls.problem) and not ls.solution_revealed:
        fb["mistakes"] = [m for m in fb["mistakes"] if not leaks_solution(str(m), ls.problem)]
    ls.total_attempts += 1
    attempt = Attempt(learning_session_id=ls.id, attempt_number=ls.total_attempts, student_submission=code,
                      ai_feedback=jdump(fb), assessment_status=fb["status"], is_final=is_final)
    db.add(attempt)
    if is_final:
        ls.final_status = fb["status"]
    db.commit()
    update_progress(db, ls)
    db.refresh(attempt)
    return {"attempt": attempt_view(attempt), "can_take_test": can_take_test(ls), "final_status": ls.final_status}


# ------------------------------------------------------------------ solution
def reveal_solution(db, ls):
    if ls.current_stage == "concept":
        raise err(409, "Read the concept explanation first.")
    if not ls.solution_json:
        data = gemini.generate(prompts.PERSONA, prompts.solution_prompt(ls.problem, ls.problem.expected_solution), temperature=0.3)
        if not isinstance(data, dict) or not data.get("line_by_line") or not data.get("logic_explanation"):
            raise gemini.GeminiError("Gemini returned an incomplete solution explanation. Please try again.", 502, "gemini_invalid")
        data["complete_code"] = ls.problem.expected_solution  # reference code comes from the database, not from the model
        data["execution_note"] = "This explanation comes from reading the code. The program was not compiled or run by ClueCraft."
        ls.solution_json = jdump(data)
    ls.solution_revealed = True
    db.commit()
    return jload(ls.solution_json)


# ------------------------------------------------------------------ follow-up test
def _valid_questions(data):
    qs = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(qs, list) or not (2 <= len(qs) <= 4):
        return None
    clean = []
    for q in qs:
        if not isinstance(q, dict) or not q.get("question") or not q.get("correct_answer"):
            return None
        t = q.get("question_type")
        if t not in ("multiple_choice", "predict_output", "conceptual"):
            return None
        opts = _list(q.get("options"))
        ans = str(q["correct_answer"]).strip()
        if t == "multiple_choice":
            if len(opts) != 4 or ans[:1].upper() not in "ABCD":
                return None
            ans = ans[:1].upper()
        else:
            opts = []
        clean.append({"question": str(q["question"]), "question_type": t, "options": opts, "correct_answer": ans})
    return clean if any(c["question_type"] == "multiple_choice" for c in clean) else None


def generate_test(db, ls):
    if not can_take_test(ls):
        raise err(409, "Submit your final code (or view the solution) before the follow-up test.")
    if not ls.checks:
        qs = None
        for _ in range(2):
            qs = _valid_questions(gemini.generate(prompts.PERSONA, prompts.test_prompt(
                ls.problem, ls.solution_revealed, ls.hints_used, ls.final_status, TEST_QUESTIONS), temperature=0.6))
            if qs:
                break
        if not qs:
            raise gemini.GeminiError("Gemini could not create valid test questions. Please try again.", 502, "test_invalid")
        for i, q in enumerate(qs, 1):
            db.add(UnderstandingCheck(learning_session_id=ls.id, question_number=i, question=q["question"],
                                      question_type=q["question_type"], options=jdump(q["options"]), correct_answer=q["correct_answer"]))
        db.commit()
        db.refresh(ls)
    if ls.current_stage == "coding":
        ls.current_stage = "test"
        db.commit()
    return [check_view(c) for c in ls.checks]


def _finish_test_if_done(db, ls):
    if all(c.student_answer is not None for c in ls.checks):
        pts = sum(1.0 if c.evaluation_status == "Correct" else 0.5 if c.evaluation_status == "Partially Correct" else 0 for c in ls.checks)
        ls.test_score = round(100.0 * pts / len(ls.checks), 1)
        ls.current_stage = "understanding"
        db.commit()
        update_progress(db, ls)
        return True
    return False


def answer_question(db, ls, question_id, answer):
    if ls.current_stage != "test":
        raise err(409, "The follow-up test is not active.")
    check = next((c for c in ls.checks if c.id == question_id), None)
    if not check:
        raise err(404, "Question not found.")
    if check.student_answer is not None:
        raise err(409, "This question was already answered.")
    answer = answer.strip()
    if check.question_type == "multiple_choice":
        answer = answer[:1].upper()
        if answer not in "ABCD" or not answer:
            raise err(422, "Choose option A, B, C or D.")
    check.student_answer = answer
    fb = None
    for _ in range(2):
        cand = gemini.generate(prompts.PERSONA, prompts.answer_prompt(ls.problem, check), temperature=0.1)
        if isinstance(cand, dict) and cand.get("status") in EVAL and cand.get("explanation"):
            fb = cand
            break
    if fb is None:
        db.rollback()
        raise gemini.GeminiError("Gemini returned an invalid evaluation. Please submit the answer again.", 502, "eval_invalid")
    status = fb["status"]
    if check.question_type == "multiple_choice":  # objective answers are decided by the backend, Gemini explains
        status = "Correct" if answer == check.correct_answer else "Incorrect"
    check.evaluation_status = status
    check.answered_at = utcnow()
    check.ai_feedback = jdump({"correct_answer": str(fb.get("correct_answer", check.correct_answer)), "explanation": str(fb.get("explanation", "")),
                               "why_correct": str(fb.get("why_correct", "")), "misunderstanding": str(fb.get("misunderstanding", "")) if status != "Correct" else ""})
    db.commit()
    done = _finish_test_if_done(db, ls)
    return {"check": check_view(check), "test_complete": done, "test_score": ls.test_score,
            "answered": len([c for c in ls.checks if c.student_answer is not None]), "total": len(ls.checks)}


# ------------------------------------------------------------------ understanding & summary
def recommend_next(db, ls):
    done = {r.problem_id for r in db.query(Progress).filter(Progress.anonymous_session_id == ls.anonymous_session_id, Progress.is_completed.is_(True))}
    probs = db.query(Problem).order_by(Problem.sort_order).all()
    ordered = [p for p in probs if p.sort_order > ls.problem.sort_order] + [p for p in probs if p.sort_order < ls.problem.sort_order]
    for p in ordered:
        if p.id not in done:
            return {"id": p.id, "title": p.title, "topic": p.topic.name}
    return None


def confirm_understanding(db, ls, response):
    if ls.current_stage != "understanding":
        raise err(409, "Finish the follow-up test first.")
    status = {"yes": "understood", "partial": "partial", "no": "not_understood"}[response]
    followup = None
    if response != "yes":
        weak = [c.question for c in ls.checks if c.evaluation_status != "Correct"] or ["general concept"]
        summary = f"score {ls.test_score}% - " + "; ".join(f"Q{c.question_number}: {c.evaluation_status}" for c in ls.checks)
        followup = gemini.generate(prompts.PERSONA, prompts.understanding_prompt(ls.problem, response, weak, summary), temperature=0.6)
        if not isinstance(followup, dict) or not followup.get("revision"):
            raise gemini.GeminiError("Gemini returned an incomplete revision. Please try again.", 502, "gemini_invalid")
        ls.understanding_followup = jdump(followup)
    ls.understanding_status = status
    ls.current_stage = "completed"
    ls.completed_at = utcnow()
    db.commit()
    update_progress(db, ls)
    return {"understanding_status": status, "followup": followup, "recommended_next": recommend_next(db, ls)}


def build_summary(db, ls):
    checks = ls.checks
    stats = {"problem_title": ls.problem.title, "topic": ls.problem.topic.name,
             "concept_explanation_completed": bool(ls.concept_explanation),
             "total_attempts": ls.total_attempts, "total_hints_used": ls.hints_used,
             "final_assessment": ls.final_status or "No final submission", "solution_viewed": ls.solution_revealed,
             "test_score": ls.test_score, "correct_answers": len([c for c in checks if c.evaluation_status == "Correct"]),
             "partially_correct_answers": len([c for c in checks if c.evaluation_status == "Partially Correct"]),
             "incorrect_answers": len([c for c in checks if c.evaluation_status == "Incorrect"]),
             "total_questions": len(checks), "understanding": ls.understanding_status,
             "learning_status": {"understood": "Concept understood", "partial": "Partially understood - revise", "not_understood": "Needs more practice"}.get(ls.understanding_status, "In progress")}
    cached = jload(ls.summary_json, None)
    note = (cached or {}).get("ai_note")
    if ls.current_stage == "completed" and not note:
        try:
            note = gemini.generate(prompts.PERSONA, prompts.summary_prompt(ls.problem, stats), temperature=0.5)
            ls.summary_json = jdump({"ai_note": note})
            db.commit()
        except gemini.GeminiError:
            note = None  # statistics below still come from the database
    return {"stats": stats, "ai_note": note, "recommended_next": recommend_next(db, ls)}


# ------------------------------------------------------------------ tutor chat
def tutor_chat(db, ls, message, code):
    if ls.current_stage == "concept":
        raise err(409, "Finish reading the concept first, then the tutor can help with your code.")
    history = ls.messages[-10:]
    prompt = prompts.chat_prompt(ls.problem, code, history, message, ls.solution_revealed, hints_context(ls), concept_summary(ls))
    reply = None
    for strict in (False, True):
        text = gemini.generate(prompts.PERSONA, prompt + ("\nDo NOT include any code block or full solution." if strict else ""),
                               json_mode=False, temperature=0.6)
        if ls.solution_revealed or not leaks_solution(text, ls.problem):
            reply = text
            break
    if reply is None:
        raise gemini.GeminiError("The tutor's reply was withheld because it gave away too much of the solution. Please ask again.", 502, "chat_leak")
    db.add(ChatMessage(learning_session_id=ls.id, role="student", content=message))
    db.add(ChatMessage(learning_session_id=ls.id, role="tutor", content=reply))
    db.commit()
    return reply


# ------------------------------------------------------------------ dashboard / progress / history
def history_row(ls):
    return {"session_id": ls.id, "problem_id": ls.problem_id, "problem_title": ls.problem.title, "topic": ls.problem.topic.name,
            "date": ls.started_at.isoformat(), "updated_at": ls.updated_at.isoformat(), "stage": ls.current_stage,
            "attempts": ls.total_attempts, "hints_used": ls.hints_used, "final_status": ls.final_status,
            "test_score": ls.test_score, "understanding_status": ls.understanding_status, "solution_revealed": ls.solution_revealed}


def history(db, anon):
    rows = db.query(LearningSession).filter_by(anonymous_session_id=anon.id).order_by(LearningSession.id.desc()).all()
    return [history_row(r) for r in rows]


def overview(db, anon):
    sessions = db.query(LearningSession).filter_by(anonymous_session_id=anon.id).order_by(LearningSession.updated_at.desc()).all()
    progress = db.query(Progress).filter_by(anonymous_session_id=anon.id).all()
    done_ids = {p.problem_id for p in progress if p.is_completed}
    attempted_ids = {s.problem_id for s in sessions if s.total_attempts > 0}
    scores = [s.test_score for s in sessions if s.test_score is not None]
    tests = defaultdict(int)
    topics = []
    for t in db.query(Topic).order_by(Topic.sort_order).all():
        ids = {p.id for p in t.problems}
        topics.append({"id": t.id, "name": t.name, "total": len(ids), "completed": len(ids & done_ids), "attempted": len(ids & attempted_ids)})
    open_session = next((s for s in sessions if s.current_stage != "completed"), None)
    next_prob = None
    for p in db.query(Problem).order_by(Problem.sort_order).all():
        if p.id not in done_ids:
            next_prob = {"id": p.id, "title": p.title, "topic": p.topic.name, "short_description": p.short_description}
            break
    return {
        "problems_attempted": len(attempted_ids), "problems_completed": len(done_ids),
        "learning_sessions": len(sessions), "total_hints_used": sum(s.hints_used for s in sessions),
        "tests_taken": len(scores), "average_test_score": round(sum(scores) / len(scores), 1) if scores else None,
        "total_problems": db.query(func.count(Problem.id)).scalar(),
        "topics": topics, "recent_activity": [history_row(s) for s in sessions[:6]],
        "continue_session": history_row(open_session) if open_session else None,
        "recommended_next": next_prob,
    }


# ------------------------------------------------------------------ optional secure execution (Judge0)
def run_code(code, stdin):
    if not settings.JUDGE0_URL:
        raise err(501, "Code execution is not configured. Set JUDGE0_URL in .env to enable Run Code.")
    headers = {"Content-Type": "application/json"}
    if settings.JUDGE0_API_KEY:
        headers["X-Auth-Token"] = settings.JUDGE0_API_KEY
    try:
        r = httpx.post(f"{settings.JUDGE0_URL}/submissions?base64_encoded=false&wait=true",
                       json={"source_code": code, "language_id": 50, "stdin": stdin or ""}, headers=headers, timeout=30)
        r.raise_for_status()
        d = r.json()
    except (httpx.HTTPError, ValueError):
        raise err(502, "The code execution service could not be reached.")
    return {"stdout": d.get("stdout"), "stderr": d.get("stderr"), "compile_output": d.get("compile_output"),
            "status": (d.get("status") or {}).get("description"), "time": d.get("time"), "executed_by": "Judge0"}
