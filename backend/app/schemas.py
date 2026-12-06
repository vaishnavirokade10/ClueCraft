from typing import Literal, Optional

from pydantic import BaseModel, Field

from .config import settings


class StartSession(BaseModel):
    problem_id: int
    new: bool = False


class CodeBody(BaseModel):
    code: str = Field(..., max_length=settings.MAX_CODE_CHARS)


class AttemptBody(BaseModel):
    code: str = Field(..., min_length=1, max_length=settings.MAX_CODE_CHARS)
    is_final: bool = False


class HintBody(BaseModel):
    code: str = Field("", max_length=settings.MAX_CODE_CHARS)


class ChatBody(BaseModel):
    message: str = Field(..., min_length=1, max_length=settings.MAX_CHAT_CHARS)
    code: str = Field("", max_length=settings.MAX_CODE_CHARS)


class AnswerBody(BaseModel):
    question_id: int
    answer: str = Field(..., min_length=1, max_length=500)


class UnderstandingBody(BaseModel):
    response: Literal["yes", "partial", "no"]


class RunBody(BaseModel):
    code: str = Field(..., min_length=1, max_length=settings.MAX_CODE_CHARS)
    stdin: Optional[str] = Field("", max_length=2000)
