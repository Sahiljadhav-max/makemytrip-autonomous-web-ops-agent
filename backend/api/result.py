import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.runs import get_workflow
from database.db import get_db
from database.models import Comparison, ExtractedRecord, Run

router = APIRouter(prefix="/api/runs", tags=["result"])


class ResultRecord(BaseModel):
    id: int
    entity: str
    observed_value: str
    value_type: str
    numeric_value: float | None
    currency: str | None
    snippet: str
    source_url: str
    confidence: float
    needs_review: bool
    validation_notes: list[str]
    observed_at: str
    data: dict
    extracted_at: datetime


class ResultChange(BaseModel):
    id: int
    entity: str
    kind: str
    change_class: str
    detail: str
    confidence: float
    created_at: datetime


class ResultOut(BaseModel):
    run_id: int
    state: str
    workflow: str | None
    summary: str
    baseline: bool
    records: list[ResultRecord]
    changes: list[ResultChange]


@router.get("/{run_id}/result", response_model=ResultOut)
def get_result(run_id: int, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    records = (
        db.query(ExtractedRecord)
        .filter(ExtractedRecord.run_id == run_id)
        .order_by(ExtractedRecord.id)
        .all()
    )
    changes = (
        db.query(Comparison)
        .filter(Comparison.run_id == run_id)
        .order_by(Comparison.id)
        .all()
    )
    summary = run.summary or ""

    return ResultOut(
        run_id=run.id,
        state=run.state,
        workflow=get_workflow(db, run.id),
        summary=summary,
        baseline=summary.startswith("Baseline saved"),
        records=[
            ResultRecord(
                id=r.id,
                entity=r.entity,
                observed_value=r.observed_value or "",
                value_type=r.value_type or "text",
                numeric_value=r.numeric_value,
                currency=r.currency,
                snippet=r.snippet or "",
                source_url=r.source_url or "",
                confidence=r.confidence,
                needs_review=r.needs_review,
                validation_notes=json.loads(r.validation_notes or "[]"),
                observed_at=r.observed_at or "",
                data=json.loads(r.data or "{}"),
                extracted_at=r.extracted_at,
            )
            for r in records
        ],
        changes=[
            ResultChange(
                id=c.id,
                entity=c.entity,
                kind=c.change_type,
                change_class=c.change_class or "",
                detail=c.detail or "",
                confidence=c.confidence,
                created_at=c.created_at,
            )
            for c in changes
        ],
    )