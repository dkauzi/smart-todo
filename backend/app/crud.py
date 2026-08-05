"""Plain data-access functions for tasks. Kept free of HTTP concerns so they
can be unit-tested (or reused by a future CLI/worker) without spinning up FastAPI.
"""
from sqlmodel import Session, select

from .models import Task, TaskCreate, TaskUpdate, utcnow


def create_task(session: Session, data: TaskCreate) -> Task:
    task = Task.model_validate(data)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def list_tasks(session: Session) -> list[Task]:
    return list(session.exec(select(Task).order_by(Task.created_at.desc())))


def get_task(session: Session, task_id: int) -> Task | None:
    return session.get(Task, task_id)


def update_task(session: Session, task: Task, data: TaskUpdate) -> Task:
    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(task, field, value)
    task.updated_at = utcnow()
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def delete_task(session: Session, task: Task) -> None:
    session.delete(task)
    session.commit()
