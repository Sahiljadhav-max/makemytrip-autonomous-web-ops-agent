import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import Plan, Task
from schemas import PlanCreate, PlanOut

router = APIRouter(prefix="/api/plans", tags=["plans"])


def to_out(plan: Plan) -> PlanOut:
    return PlanOut(
        id=plan.id,
        task_id=plan.task_id,
        steps=json.loads(plan.steps),
        extraction_schema=json.loads(plan.extraction_schema),
        requires_approval=plan.requires_approval,
        approved=plan.approved,
        created_at=plan.created_at,
    )


@router.post("", response_model=PlanOut, status_code=201)
def create_plan(payload: PlanCreate, db: Session = Depends(get_db)):
    task = db.get(Task, payload.task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    plan = Plan(
        task_id=payload.task_id,
        steps=json.dumps(payload.steps),
        extraction_schema=json.dumps(payload.extraction_schema),
        requires_approval=payload.requires_approval,
        approved=not payload.requires_approval,
    )
    task.status = "plan_generated"
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return to_out(plan)


@router.post("/{plan_id}/approve", response_model=PlanOut)
def approve_plan(plan_id: int, db: Session = Depends(get_db)):
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    plan.approved = True
    task = db.get(Task, plan.task_id)
    task.status = "plan_approved"
    db.commit()
    db.refresh(plan)
    return to_out(plan)


@router.get("/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: int, db: Session = Depends(get_db)):
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return to_out(plan)