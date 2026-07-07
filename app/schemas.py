"""Pydantic models describing the agent's request/response contract."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .config import settings


class AgentRequest(BaseModel):
    request: str = Field(..., description="Natural language description of the work.")

    @field_validator("request")
    @classmethod
    def _validate(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("request must not be empty")
        if len(text) < 5:
            raise ValueError("request is too short to plan against")
        if len(text) > settings.max_request_chars:
            raise ValueError(
                f"request exceeds {settings.max_request_chars} characters"
            )
        return text


class PlanStep(BaseModel):
    id: int
    title: str
    section: str
    instruction: str
    status: Literal["pending", "done", "recovered"] = "pending"


class Plan(BaseModel):
    document_type: str
    document_title: str
    audience: str = "General business stakeholders"
    assumptions: list[str] = Field(default_factory=list)
    steps: list[PlanStep]


class AgentResponse(BaseModel):
    document_id: str
    summary: str
    document_type: str
    document_title: str
    planner: str
    assumptions: list[str]
    todo_list: list[PlanStep]
    document_url: str
    warnings: list[str] = Field(default_factory=list)
