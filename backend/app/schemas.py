"""Request/response shapes for the assistant (LLM) endpoint.

Kept separate from models.py because a parsed task is a *proposal*, not a
persisted record — the API never writes to the database on the caller's
behalf here, it only returns a suggestion for the client to confirm.
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class ParsedTask(BaseModel):
    title: str
    due_date: datetime | None = None
    priority: str | None = None
    source: Literal["llm", "fallback"]
    warning: str | None = None
