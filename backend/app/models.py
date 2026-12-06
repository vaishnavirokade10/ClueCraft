"""SQLAlchemy models for ClueCraft. JSON payloads are stored as text (works on MySQL & MariaDB)."""
import json
from datetime import datetime, timezone

from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Index, Integer,
                        String, Text, UniqueConstraint)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import relationship

from .database import Base

LongText = Text().with_variant(LONGTEXT(), "mysql")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def jdump(value):
    return json.dumps(value, ensure_ascii=False)


def jload(value, default=None):
    if value in (None, ""):
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


class AnonymousSession(Base):
    __tablename__ = "anonymous_sessions"
    id = Column(Integer, primary_key=True)
    session_token = Column(String(64), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    last_active_at = Column(DateTime, default=utcnow, nullable=False)


class Topic(Base):
    __tablename__ = "topics"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(255), nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)
    problems = relationship("Problem", back_populates="topic", order_by="Problem.sort_order")


class Problem(Base):
    __tablename__ = "problems"
    id = Column(Integer, primary_key=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False, index=True)
    title = Column(String(150), unique=True, nullable=False)
    difficulty = Column(String(20), default="Easy", nullable=False)
    short_description = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    sample_input = Column(Text, nullable=False)
    sample_output = Column(Text, nullable=False)
    constraints = Column(Text, nullable=False)
    learning_objectives = Column(Text, nullable=False)   # JSON list
    required_concepts = Column(Text, nullable=False)     # JSON list
    starter_code = Column(Text, nullable=False)
    expected_solution = Column(Text, nullable=False)     # PRIVATE
    evaluation_guidance = Column(Text, nullable=False)   # PRIVATE
    solution_explanation = Column(Text, nullable=False)  # PRIVATE
    sort_order = Column(Integer, default=0, nullable=False)
    topic = relationship("Topic", back_populates="problems")


class LearningSession(Base):
    __tablename__ = "learning_sessions"
    id = Column(Integer, primary_key=True)
    anonymous_session_id = Column(Integer, ForeignKey("anonymous_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False, index=True)
    current_stage = Column(String(20), default="concept", nullable=False)  # concept|coding|test|understanding|completed
    concept_explanation = Column(LongText)   # JSON
    hints_used = Column(Integer, default=0, nullable=False)
    total_attempts = Column(Integer, default=0, nullable=False)
    final_status = Column(String(30))
    test_score = Column(Float)               # percentage 0-100
    understanding_status = Column(String(20))  # understood|partial|not_understood
    understanding_followup = Column(LongText)  # JSON (revision / analogy for partial / no)
    solution_revealed = Column(Boolean, default=False, nullable=False)
    solution_json = Column(LongText)
    summary_json = Column(LongText)
    started_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    completed_at = Column(DateTime)
    problem = relationship("Problem")
    attempts = relationship("Attempt", back_populates="learning_session", order_by="Attempt.attempt_number", cascade="all, delete-orphan")
    hints = relationship("Hint", back_populates="learning_session", order_by="Hint.hint_number", cascade="all, delete-orphan")
    checks = relationship("UnderstandingCheck", back_populates="learning_session", order_by="UnderstandingCheck.question_number", cascade="all, delete-orphan")
    messages = relationship("ChatMessage", back_populates="learning_session", order_by="ChatMessage.id", cascade="all, delete-orphan")


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (UniqueConstraint("learning_session_id", "attempt_number", name="uq_attempt_number"),)
    id = Column(Integer, primary_key=True)
    learning_session_id = Column(Integer, ForeignKey("learning_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number = Column(Integer, nullable=False)
    student_submission = Column(LongText, nullable=False)
    ai_feedback = Column(LongText)   # JSON
    assessment_status = Column(String(30))
    is_final = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    learning_session = relationship("LearningSession", back_populates="attempts")


class Hint(Base):
    __tablename__ = "hints"
    __table_args__ = (UniqueConstraint("learning_session_id", "hint_number", name="uq_hint_number"),)
    id = Column(Integer, primary_key=True)
    learning_session_id = Column(Integer, ForeignKey("learning_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_id = Column(Integer, ForeignKey("attempts.id", ondelete="SET NULL"))
    hint_number = Column(Integer, nullable=False)
    hint_content = Column(Text, nullable=False)  # JSON from Gemini
    student_code = Column(LongText)              # code the hint was based on
    created_at = Column(DateTime, default=utcnow, nullable=False)
    learning_session = relationship("LearningSession", back_populates="hints")


class UnderstandingCheck(Base):
    __tablename__ = "understanding_checks"
    id = Column(Integer, primary_key=True)
    learning_session_id = Column(Integer, ForeignKey("learning_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_number = Column(Integer, nullable=False)
    question = Column(Text, nullable=False)
    question_type = Column(String(30), nullable=False)  # multiple_choice|predict_output|conceptual
    options = Column(Text)                               # JSON list for MCQ
    correct_answer = Column(Text, nullable=False)        # PRIVATE until evaluated
    student_answer = Column(Text)
    evaluation_status = Column(String(30))               # Correct|Partially Correct|Incorrect
    ai_feedback = Column(Text)                           # JSON
    created_at = Column(DateTime, default=utcnow, nullable=False)
    answered_at = Column(DateTime)
    learning_session = relationship("LearningSession", back_populates="checks")


class Progress(Base):
    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("anonymous_session_id", "problem_id", name="uq_progress"),)
    id = Column(Integer, primary_key=True)
    anonymous_session_id = Column(Integer, ForeignKey("anonymous_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)
    is_completed = Column(Boolean, default=False, nullable=False)
    attempts_count = Column(Integer, default=0, nullable=False)
    hints_count = Column(Integer, default=0, nullable=False)
    test_score = Column(Float)
    understanding_status = Column(String(20))
    completed_at = Column(DateTime)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True)
    learning_session_id = Column(Integer, ForeignKey("learning_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(10), nullable=False)  # student|tutor
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    learning_session = relationship("LearningSession", back_populates="messages")
