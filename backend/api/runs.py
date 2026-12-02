import json
from datetime import datetime
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from database.db import get_db
from services.auth_pause import resume as signal_auth_resume, waiting as auth_waiting
from database.models import Comparison, ExtractedRecord, Feedback, Plan, Run, RunLog, Task
from schemas import RunCreate, RunOut, RunStateUpdate

router = APIRouter(prefix="/api/runs", tags=["runs"])

# Allowed moves between states (my own choice; the PDF lists the states but not the transitions)
ALLOWED = {
    "running": ["waiting_auth", "extracting", "failed"],
    "waiting_auth": ["running", "failed"],
    "extracting": ["comparing", "completed", "failed", "pending_review"],
    "comparing": ["reasoning", "completed", "failed", "pending_review"],
    "reasoning": ["completed", "failed", "pending_review"],
    "pending_review": ["completed", "failed"],
    "completed": [],
    "failed": [],
}


def get_workflow(db: Session, run_id: int):
    row = (
        db.query(ExtractedRecord.workflow)
        .filter(ExtractedRecord.run_id == run_id)
        .order_by(ExtractedRecord.id)
        .first()
    )
    return row[0] if row else None


def has_review_decision(db: Session, run_id: int) -> bool:
    """True for a run-level review decision or a decision about a flagged finding."""
    return (
        db.query(Feedback.id)
        .outerjoin(Comparison, Feedback.comparison_id == Comparison.id)
        .filter(
            Feedback.run_id == run_id,
            or_(Feedback.comparison_id.is_(None), Comparison.review_required.is_(True)),
        )
        .first()
        is not None
    )


def to_out(run: Run, db: Session = None) -> RunOut:
    return RunOut(
        id=run.id,
        task_id=run.task_id,
        plan_id=run.plan_id,
        state=run.state,
        failure_reason=run.failure_reason,
        step_log=json.loads(run.step_log),
        started_at=run.started_at,
        updated_at=run.updated_at,
        summary=run.summary,
        workflow=get_workflow(db, run.id) if db is not None else None,
    )


def add_log(run: Run, message: str):
    log = json.loads(run.step_log or "[]")
    log.append({"time": datetime.utcnow().isoformat(), "state": run.state, "message": message})
    run.step_log = json.dumps(log)


@router.post("", response_model=RunOut, status_code=201)
def create_run(payload: RunCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    plan = db.get(Plan, payload.plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    if not plan.approved:
        raise HTTPException(status_code=400, detail="Plan is not approved yet")

    run = Run(task_id=plan.task_id, plan_id=plan.id, state="running")
    add_log(run, "Run started")
    task = db.get(Task, plan.task_id)
    task.status = "running"
    db.add(run)
    db.commit()
    db.refresh(run)
    response = to_out(run, db)

    # Start only after the run is committed. execute_run opens its own DB session.
    # Import here to avoid a circular import: engine_runner imports update_state.
    from services.engine_runner import execute_run
    background_tasks.add_task(execute_run, run.id)
    return response


@router.get("", response_model=list[RunOut])
def list_runs(db: Session = Depends(get_db)):
    runs = db.query(Run).order_by(Run.id.desc()).all()
    return [to_out(run, db) for run in runs]


@router.get("/{run_id}", response_model=RunOut)
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return to_out(run, db)


@router.post("/{run_id}/state", response_model=RunOut)
def update_state(run_id: int, payload: RunStateUpdate, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if payload.state not in ALLOWED.get(run.state, []):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot move from '{run.state}' to '{payload.state}'",
        )
    if payload.state == "completed":
        pending = (
            db.query(Comparison)
            .filter(Comparison.run_id == run.id, Comparison.review_status == "pending")
            .count()
        )
        if pending > 0:
            raise HTTPException(
                status_code=409,
                detail=f"{pending} finding(s) still need human review",
            )
        if run.state == "pending_review" and not has_review_decision(db, run.id):
            raise HTTPException(
                status_code=409,
                detail="This run is waiting for a human review decision",
            )
    run.state = payload.state
    run.updated_at = datetime.utcnow()
    if payload.state == "failed":
        run.failure_reason = payload.message
    if payload.summary:
        run.summary = payload.summary
    message = payload.message or f"Moved to {payload.state}"
    add_log(run, message)
    db.add(RunLog(run_id=run.id, state=payload.state, message=message))
    task = db.get(Task, run.task_id)
    task.status = payload.state
    db.commit()
    db.refresh(run)
    return to_out(run, db)



@router.post("/{run_id}/resume-auth")
def resume_auth(run_id: int, db: Session = Depends(get_db)):
    """Signal the active browser worker; never bypass login verification."""
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.state != "waiting_auth" or not auth_waiting(run_id):
        raise HTTPException(status_code=409, detail="Run is not waiting for live authentication")
    if not signal_auth_resume(run_id):
        raise HTTPException(status_code=409, detail="Authentication already resumed")
    return {"ok": True, "run_id": run_id, "message": "Continue signal sent; verifying login"}
