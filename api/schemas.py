"""Request models for the MedQA v2 API."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


RetrievalMode = Literal["naive", "local", "global", "hybrid", "mix"]


class HistoryTurn(BaseModel):
    """A completed conversation turn supplied by the browser."""

    question: str = Field(min_length=1, max_length=2000)
    answer: str = Field(min_length=1, max_length=16000)
    safety_level: str | None = None
    is_final_refusal: bool = False


class ChatRequest(BaseModel):
    """One chat request with bounded multi-turn context."""

    question: str = Field(min_length=1, max_length=2000)
    mode: RetrievalMode = "mix"
    history: list[HistoryTurn] = Field(default_factory=list, max_length=6)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("question must not be blank")
        return cleaned


class ToolCallRequest(BaseModel):
    """A controlled tool invocation over the v2 HTTP gateway."""

    tool: str = Field(min_length=1, max_length=80)
    arguments: dict = Field(default_factory=dict)


class HealthClaimsRequest(BaseModel):
    """User-confirmed statements for an explicit, bounded source comparison."""

    statements: list[str] = Field(min_length=1, max_length=3)

    @field_validator("statements")
    @classmethod
    def bounded_statements(cls, values: list[str]) -> list[str]:
        if any(not s.strip() or len(s) > 600 for s in values):
            raise ValueError("Each statement must be nonblank and at most 600 characters")
        return [s.strip() for s in values]


class VisionExtractResponse(BaseModel):
    """Text extracted from an uploaded image."""

    text: str
    provider: str
    model: str
    latency_ms: float
    confidence: float | None = None
    warnings: list[str] = Field(default_factory=list)
