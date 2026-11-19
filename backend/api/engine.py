"""Starts the workflow engine for a run, and returns everything the screens need in one call."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.compare import ChangeOut
from api.extract import ExtractedRecordOut, record_to_out
from api.runs import add_log, to_out
from database.db import get_db
from database.models import Comparison, ExtractedRecord, Run
from schemas import RunOut
from services.engine_runner import execute_run

router = APIRouter(prefix="/api/runs", tags=["engine"])

STARTED = "Engine started"


class ResultOut(BaseModel):
    run: RunOut
    baseline: bool          # True on the first run of a workflow: nothing to compare yet
    report: str             # the text report (empty until the run has finished)
    records: list[ExtractedRecordOut]
    changes: list[ChangeOut]


@router.post("/{run_id}/execute", response_model=RunOut, status_code=202)
def execute(run_id: int, background: BackgroundTasks, db: Session = Depends(get_db)):
    """Start the engine for a run that is in state 'running'. Returns at once; poll GET /api/runs/{id}."""
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.state != "running":
        raise HTTPException(status_code=400, detail=f"Only a 'running' run can be executed, this one is '{run.state}'")
    if STARTED in run.step_log:
        raise HTTPException(status_code=409, detail="The engine was already started for this run")

    add_log(run, STARTED)
    db.commit()
    background.add_task(execute_run, run_id)
    return to_out(run)


@router.get("/{run_id}/result", response_model=ResultOut)
def get_result(run_id: int, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    records = db.query(ExtractedRecord).filter(ExtractedRecord.run_id == run_id).order_by(ExtractedRecord.id).all()
    rows = db.query(Comparison).filter(Comparison.run_id == run_id).order_by(Comparison.id).all()
    return ResultOut(
        run=to_out(run),
        # A comparison run always has one row per item, so no rows means this was the first (baseline) run
        baseline=run.state in ("completed", "pending_review") and len(rows) == 0,
        report=run.summary,
        records=[record_to_out(r) for r in records],
        changes=[ChangeOut(id=c.id, run_id=c.run_id, entity=c.entity, kind=c.change_type,
                           detail=c.detail, confidence=c.confidence, created_at=c.created_at) for c in rows],
    )
