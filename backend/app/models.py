"""Task persistence model plus the request/response shapes derived from it."""
from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    """Naive UTC timestamp — kept naive so it compares cleanly with the
    naive due_date values produced by both the LLM and fallback parsers."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TaskBase(SQLModel):
    title: str = Field(min_length=1, max_length=200)
    done: bool = False
    priority: str | None = Field(default=None, description="low | medium | high")
    due_date: datetime | None = None


class Task(TaskBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class TaskCreate(TaskBase):
    pass


class TaskUpdate(SQLModel):
    title: str | None = None
    done: bool | None = None
    priority: str | None = None
    due_date: datetime | None = None


class TaskRead(TaskBase):
    id: int
    created_at: datetime
    updated_at: datetime
