"""
Strict Pydantic schemas for Phase 15.4 AskJANVISHWAS public Q&A endpoints (AI_API.md §6).
"""
from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AskQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=2, max_length=500)
    reporting_period: str | None = Field(default=None, max_length=64)
    conversation_id: str | None = Field(default=None, max_length=64)
    language: Literal["en", "hi", "mr"] | None = None
    use_optional_llm: bool = False


class PublicAssistantQuestionRequest(AskQuestionRequest):
    organization_id: UUID | None = None


class AskReportingPeriodDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: str | None = None
    end_date: str | None = None
    label: str


class AskResponseEnvelope(BaseModel):
    data: dict[str, Any]
    request_id: str
