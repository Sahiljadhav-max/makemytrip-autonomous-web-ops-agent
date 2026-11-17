import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.runs import add_log
from database.db import get_db
from database.models import ExtractedRecord, Run, RunLog, Snapshot
from schemas import ExtractOut, ExtractRequest, ExtractedRecordOut

router = APIRouter(prefix="/api/extract", tags=["extract"])

# Records below this confidence are flagged (my own choice; the PDF only says to flag low confidence)
LOW_CONFIDENCE_THRESHOLD = 0.6


def record_to_out(rec: ExtractedRecord) -> ExtractedRecordOut:
    return ExtractedRecordOut(
        id=rec.id,
        run_id=rec.run_id,
        snapshot_id=rec.snapshot_id,
        workflow=rec.workflow,
        entity=rec.entity,
        data=json.loads(rec.data or "{}"),
        source_url=rec.source_url,
        confidence=rec.confidence,
        low_confidence=rec.low_confidence,
        notes=rec.notes,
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
            data=json.dumps(item.data),
            source_url=item.source_url,
            confidence=item.confidence,
            low_confidence=item.confidence < LOW_CONFIDENCE_THRESHOLD,
            notes=item.notes,
        )
        db.add(rec)
        saved.append(rec)

    low_count = sum(1 for r in saved if r.low_confidence)
    message = f"Extracted {len(saved)} records ({low_count} low confidence)"
    add_log(run, message)
    run.updated_at = datetime.utcnow()
    db.add(RunLog(run_id=run.id, state=run.state, message=message))
    db.commit()
    for rec in saved:
        db.refresh(rec)

    return ExtractOut(
        run_id=run.id,
        total=len(saved),
        low_confidence_count=low_count,
        records=[record_to_out(r) for r in saved],
    )