import json
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

# The AI layer lives in <repo root>/agents, one folder above backend/
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from agents.planner.ai_planner import generate_ai_plan  # noqa: E402
from database.db import get_db  # noqa: E402
from database.models import Plan, Task  # noqa: E402
from services.ai_logging import call_and_log  # noqa: E402

router = APIRouter(prefix="/api/ai", tags=["ai"])


class AiPlanRequest(BaseModel):
    task_id: int
    url_hint: str = ""


class AiPlanOut(BaseModel):
    plan_id: int
    task_id: int
    objective_summary: str
    steps: list[dict]
    extraction_schema: dict
    requires_approval: bool
    approved: bool
    risk_warnings: list[str]


def split_csv(text: str) -> list[str]:
    return [x.strip() for x in (text or "").split(",") if x.strip()]


@router.post("/plan", response_model=AiPlanOut, status_code=201)
def create_ai_plan(payload: AiPlanRequest, db: Session = Depends(get_db)):
    task = db.get(Task, payload.task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    result = call_and_log(
        db, "plan", generate_ai_plan,
        objective=task.objective,
        target_domains=split_csv(task.target_domains),
        expected_fields=split_csv(task.expected_fields),
        url_hint=payload.url_hint,
    )
    if not result.get("ok"):
        raise HTTPException(
            status_code=502,
            detail={"error_type": result.get("error_type"), "detail": result.get("detail")},
        )

    plan_data = result["plan"]
    plan = Plan(
        task_id=task.id,
        steps=json.dumps(plan_data["steps"]),
        extraction_schema=json.dumps(plan_data["extraction_schema"]),
        requires_approval=plan_data["requires_approval"],
        approved=not plan_data["requires_approval"],
    )
    task.status = "plan_generated"
    db.add(plan)
    db.commit()
    db.refresh(plan)

    return AiPlanOut(
        plan_id=plan.id,
        task_id=task.id,
        objective_summary=plan_data["objective_summary"],
        steps=plan_data["steps"],
        extraction_schema=plan_data["extraction_schema"],
        requires_approval=plan.requires_approval,
        approved=plan.approved,
        risk_warnings=plan_data["risk_warnings"],
    )