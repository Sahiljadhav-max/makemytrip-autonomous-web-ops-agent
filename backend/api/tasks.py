from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import Task
from schemas import TaskCreate, TaskOut

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def to_out(task: Task) -> TaskOut:
    return TaskOut(
        id=task.id,
        name=task.name,
        objective=task.objective,
        target_domains=[d for d in task.target_domains.split(",") if d],
        frequency=task.frequency,
        expected_fields=[f for f in task.expected_fields.split(",") if f],
        status=task.status,
        created_at=task.created_at,
    )


@router.post("", response_model=TaskOut, status_code=201)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    task = Task(
        name=payload.name,
        objective=payload.objective,
        target_domains=",".join(payload.target_domains),
        frequency=payload.frequency,
        expected_fields=",".join(payload.expected_fields),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return to_out(task)


@router.get("", response_model=list[TaskOut])
def list_tasks(db: Session = Depends(get_db)):
    tasks = db.query(Task).order_by(Task.id.desc()).all()
    return [to_out(t) for t in tasks]