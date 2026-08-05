from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from .. import crud
from ..database import get_session
from ..models import TaskCreate, TaskRead, TaskUpdate

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskRead])
def list_tasks(session: Session = Depends(get_session)):
    return crud.list_tasks(session)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(data: TaskCreate, session: Session = Depends(get_session)):
    return crud.create_task(session, data)


def _get_task_or_404(task_id: int, session: Session):
    task = crud.get_task(session, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@router.get("/{task_id}", response_model=TaskRead)
def get_task(task_id: int, session: Session = Depends(get_session)):
    return _get_task_or_404(task_id, session)


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(task_id: int, data: TaskUpdate, session: Session = Depends(get_session)):
    task = _get_task_or_404(task_id, session)
    return crud.update_task(session, task, data)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, session: Session = Depends(get_session)):
    task = _get_task_or_404(task_id, session)
    crud.delete_task(session, task)
