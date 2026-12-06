"""Thin route handlers: validate -> call services -> return JSON."""
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import services as svc
from .config import settings
from .database import get_db
from .models import AnonymousSession, Problem, Topic, utcnow
from .schemas import (AnswerBody, AttemptBody, ChatBody, CodeBody, HintBody, RunBody,
                      StartSession, UnderstandingBody)

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------- dependencies
def get_anon(x_session_token: Optional[str] = Header(None), db: Session = Depends(get_db)):
    if not x_session_token:
        raise HTTPException(401, "Missing anonymous session token.")
    anon = db.query(AnonymousSession).filter(AnonymousSession.session_token == x_session_token).first()
    if not anon:
        raise HTTPException(401, "Unknown anonymous session. Create a new one.")
    svc.touch(db, anon)
    return anon


def get_optional_anon(x_session_token: Optional[str] = Header(None), db: Session = Depends(get_db)):
    if not x_session_token:
        return None
    return db.query(AnonymousSession).filter(AnonymousSession.session_token == x_session_token).first()


def owned(session_id: int, anon=Depends(get_anon), db: Session = Depends(get_db)):
    return svc.get_owned_session(db, session_id, anon)


# ---------------------------------------------------------------- health / config
@router.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": "connected" if db_ok else "unavailable",
            "gemini_configured": bool(settings.GEMINI_API_KEY), "gemini_model": settings.GEMINI_MODEL,
            "execution_enabled": bool(settings.JUDGE0_URL)}


@router.get("/config")
def config():
    return {"execution_enabled": bool(settings.JUDGE0_URL), "max_code_chars": settings.MAX_CODE_CHARS,
            "max_hints": settings.MAX_HINTS, "gemini_configured": bool(settings.GEMINI_API_KEY)}


# ---------------------------------------------------------------- anonymous sessions
@router.post("/sessions/anonymous", status_code=201)
def create_anonymous(db: Session = Depends(get_db)):
    anon = AnonymousSession(session_token=secrets.token_hex(24))
    db.add(anon)
    db.commit()
    return {"session_token": anon.session_token, "created_at": anon.created_at.isoformat()}


@router.get("/sessions/anonymous/{token}")
def get_anonymous(token: str, db: Session = Depends(get_db)):
    anon = db.query(AnonymousSession).filter(AnonymousSession.session_token == token).first()
    if not anon:
        raise HTTPException(404, "Anonymous session not found.")
    svc.touch(db, anon)
    return {"valid": True, "created_at": anon.created_at.isoformat(), "last_active_at": anon.last_active_at.isoformat()}


# ---------------------------------------------------------------- topics / problems
@router.get("/topics")
def topics(db: Session = Depends(get_db), anon=Depends(get_optional_anon)):
    return svc.list_topics(db, anon)


@router.get("/topics/{topic_id}/problems")
def topic_problems(topic_id: int, db: Session = Depends(get_db), anon=Depends(get_optional_anon)):
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(404, "Topic not found.")
    return {"topic": {"id": topic.id, "name": topic.name, "description": topic.description},
            "problems": svc.list_problems(db, anon, topic_id)}


@router.get("/problems")
def problems(db: Session = Depends(get_db), anon=Depends(get_optional_anon)):
    return svc.list_problems(db, anon)


@router.get("/problems/{problem_id}")
def problem(problem_id: int, db: Session = Depends(get_db)):
    p = db.query(Problem).filter(Problem.id == problem_id).first()
    if not p:
        raise HTTPException(404, "Problem not found.")
    return svc.problem_public(p)


# ---------------------------------------------------------------- learning sessions
@router.post("/learning-sessions", status_code=201)
def start(body: StartSession, db: Session = Depends(get_db), anon=Depends(get_anon)):
    ls = svc.start_session(db, anon, body.problem_id, body.new)
    return svc.session_view(db, ls)


@router.get("/learning-sessions/{session_id}")
def get_session(ls=Depends(owned), db: Session = Depends(get_db)):
    return svc.session_view(db, ls)


@router.post("/learning-sessions/{session_id}/concept")
def concept(ls=Depends(owned), db: Session = Depends(get_db)):
    return {"concept": svc.generate_concept(db, ls)}


@router.post("/learning-sessions/{session_id}/concept/reexplain")
def reexplain(ls=Depends(owned), db: Session = Depends(get_db)):
    return {"concept": svc.generate_concept(db, ls, simpler=True)}


@router.post("/learning-sessions/{session_id}/ready")
def ready(ls=Depends(owned), db: Session = Depends(get_db)):
    svc.confirm_ready(db, ls)
    return svc.session_view(db, ls)


@router.post("/learning-sessions/{session_id}/attempts", status_code=201)
def attempt(body: AttemptBody, ls=Depends(owned), db: Session = Depends(get_db)):
    return svc.submit_attempt(db, ls, body.code, body.is_final)


@router.get("/learning-sessions/{session_id}/attempts")
def attempts(ls=Depends(owned)):
    return [svc.attempt_view(a) for a in ls.attempts]


@router.post("/learning-sessions/{session_id}/hints", status_code=201)
def hint(body: HintBody, ls=Depends(owned), db: Session = Depends(get_db)):
    return svc.request_hint(db, ls, body.code)


@router.post("/learning-sessions/{session_id}/chat")
def chat(body: ChatBody, ls=Depends(owned), db: Session = Depends(get_db)):
    return {"reply": svc.tutor_chat(db, ls, body.message, body.code)}


@router.post("/learning-sessions/{session_id}/solution")
def solution(ls=Depends(owned), db: Session = Depends(get_db)):
    return {"solution": svc.reveal_solution(db, ls), "can_take_test": True}


@router.post("/learning-sessions/{session_id}/test/generate")
def test_generate(ls=Depends(owned), db: Session = Depends(get_db)):
    return {"questions": svc.generate_test(db, ls)}


@router.post("/learning-sessions/{session_id}/test/answer")
def test_answer(body: AnswerBody, ls=Depends(owned), db: Session = Depends(get_db)):
    return svc.answer_question(db, ls, body.question_id, body.answer)


@router.post("/learning-sessions/{session_id}/understanding")
def understanding(body: UnderstandingBody, ls=Depends(owned), db: Session = Depends(get_db)):
    return svc.confirm_understanding(db, ls, body.response)


@router.get("/learning-sessions/{session_id}/summary")
def summary(ls=Depends(owned), db: Session = Depends(get_db)):
    return svc.build_summary(db, ls)


@router.post("/run")
def run(body: RunBody, anon=Depends(get_anon)):
    return svc.run_code(body.code, body.stdin)


# ---------------------------------------------------------------- progress / history
@router.get("/progress/{token}")
def progress(token: str, anon=Depends(get_anon), db: Session = Depends(get_db)):
    if token != anon.session_token:
        raise HTTPException(403, "This progress belongs to another anonymous session.")
    return svc.overview(db, anon)


@router.get("/progress/{token}/history")
def history(token: str, anon=Depends(get_anon), db: Session = Depends(get_db)):
    if token != anon.session_token:
        raise HTTPException(403, "This history belongs to another anonymous session.")
    return svc.history(db, anon)
