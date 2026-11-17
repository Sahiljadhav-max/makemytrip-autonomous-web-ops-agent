import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.runs import add_log
from database.db import get_db
from database.models import ExtractedRecord, Run, RunLog, Snapshot

router = APIRouter(prefix="/api/extract", tags=["extract"])

# Records below this confidence need review (contract section 5)
LOW_CONFIDENCE_THRESHOLD = 0.7


class ExtractedRecordIn(BaseModel):
    entity: str = Field(min_length=1, max_length=300)
    observed_value: str = ""
    value_type: str = "text"
    numeric_value: float | None = None
    currency: str | None = None
    snippet: str = ""
    source_url: str = Field(default="", max_length=1000)
    confidence: float = Field(ge=0, le=1)
    needs_review: bool = False
    validation_notes: list[str] = []
    observed_at: str = ""
    data: dict = {}


class ExtractRequest(BaseModel):
    run_id: int
    workflow: str = Field(min_length=1, max_length=100)
    snapshot_id: int | None = None
    records: list[ExtractedRecordIn] = Field(min_length=1)


class ExtractedRecordOut(BaseModel):
    id: int
    run_id: int
    snapshot_id: int | None
    workflow: str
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


class ExtractOut(BaseModel):
    run_id: int
    total: int
    needs_review_count: int
    records: list[ExtractedRecordOut]


def record_to_out(rec: ExtractedRecord) -> ExtractedRecordOut:
    return ExtractedRecordOut(
        id=rec.id,
        run_id=rec.run_id,
        snapshot_id=rec.snapshot_id,
        workflow=rec.workflow,
        entity=rec.entity,
        observed_value=rec.observed_value,
        value_type=rec.value_type,
        numeric_value=rec.numeric_value,
        currency=rec.currency,
        snippet=rec.snippet,
        source_url=rec.source_url,
        confidence=rec.confidence,
        needs_review=rec.needs_review,
        validation_notes=json.loads(rec.validation_notes or "[]"),
        observed_at=rec.observed_at,
        data=json.loads(rec.data or "{}"),
        extracted_at=rec.extracted_at,
    )


@router.post("", response_model=ExtractOut, status_code=201)
def extract(payload: ExtractRequest, db: Session = Depends(get_db)):
    run = db.get(Run, payload.run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.state in ("completed", "failed"):
        raise HTTPException(status_code=400, detail=f"Run is already '{run.state}'")

    if payload.snapshot_id is not None:
        snapshot = db.get(Snapshot, payload.snapshot_id)
        if snapshot is None or snapshot.run_id != run.id:
            raise HTTPException(status_code=404, detail="Snapshot not found for this run")

    saved = []
    for item in payload.records:
        rec = ExtractedRecord(
            run_id=run.id,
            snapshot_id=payload.snapshot_id,
            workflow=payload.workflow,
            entity=item.entity,
            observed_value=item.observed_value,
            value_type=item.value_type,
            numeric_value=item.numeric_value,
            currency=item.currency,
            snippet=item.snippet,
            source_url=item.source_url,
            confidence=item.confidence,
            needs_review=item.needs_review or item.confidence < LOW_CONFIDENCE_THRESHOLD,
            validation_notes=json.dumps(item.validation_notes),
            observed_at=item.observed_at,
            data=json.dumps(item.data),
        )
        db.add(rec)
        saved.append(rec)

    review_count = sum(1 for r in saved if r.needs_review)
    message = f"Extracted {len(saved)} records ({review_count} need review)"
    add_log(run, message)
    run.updated_at = datetime.utcnow()
    db.add(RunLog(run_id=run.id, state=run.state, message=message))
    db.commit()
    for rec in saved:
        db.refresh(rec)

    return ExtractOut(
        run_id=run.id,
        total=len(saved),
        needs_review_count=review_count,
        records=[record_to_out(r) for r in saved],
    )