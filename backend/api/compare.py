from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.runs import add_log
from database.db import get_db
from database.models import Comparison, Feedback, Run, RunLog

router = APIRouter(prefix="/api/compare", tags=["compare"])

# Same rule as LOW_CONFIDENCE in the agents summary.py
LOW_CONFIDENCE = 0.7


def needs_human_review(kind: str, confidence: float) -> bool:
    """A finding is flagged when data is missing or confidence is low."""
    return kind == "missing_data" or confidence < LOW_CONFIDENCE


class ChangeIn(BaseModel):
    entity: str = Field(min_length=1, max_length=300)
    kind: str = Field(min_length=1, max_length=50)
    detail: str = ""
    confidence: float = Field(default=1.0, ge=0, le=1)


class CompareRequest(BaseModel):
    run_id: int
    changes: list[ChangeIn]


class ChangeOut(BaseModel):
    id: int
    run_id: int
    entity: str
    kind: str
    detail: str
    confidence: float
    review_required: bool = False
    review_status: str = "not_required"
    created_at: datetime


class CompareOut(BaseModel):
    run_id: int
    total: int
    changes: list[ChangeOut]


@router.post("", response_model=CompareOut, status_code=201)
def save_changes(payload: CompareRequest, db: Session = Depends(get_db)):
    run = db.get(Run, payload.run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    # My own choice: same rule as /api/extract
    if run.state in ("completed", "failed"):
        raise HTTPException(status_code=400, detail=f"Run is already '{run.state}'")

    # Reviewer feedback points to comparison IDs, so reviewed comparisons must not be deleted
    has_feedback = (
        db.query(Feedback.id)
        .join(Comparison, Feedback.comparison_id == Comparison.id)
        .filter(Comparison.run_id == run.id)
        .first()
    )
    if has_feedback is not None:
        raise HTTPException(
            status_code=409,
            detail="Feedback is already recorded for this run's findings, so they cannot be replaced",
        )

    # Sending changes again for the same run replaces the old ones (only when none has feedback)
    db.query(Comparison).filter(Comparison.run_id == run.id).delete()

    rows = []
    for c in payload.changes:
        flagged = needs_human_review(c.kind, c.confidence)
        rows.append(
            Comparison(
                run_id=run.id,
                entity=c.entity,
                change_type=c.kind,
                detail=c.detail,
                confidence=c.confidence,
                review_required=flagged,
                review_status="pending" if flagged else "not_required",
            )
        )
    db.add_all(rows)

    message = f"Saved {len(rows)} change(s)"
    add_log(run, message)
    run.updated_at = datetime.utcnow()
    db.add(RunLog(run_id=run.id, state=run.state, message=message))
    db.commit()
    for r in rows:
        db.refresh(r)

    return CompareOut(
        run_id=run.id,
        total=len(rows),
        changes=[
            ChangeOut(
                id=r.id, run_id=r.run_id, entity=r.entity, kind=r.change_type,
                detail=r.detail, confidence=r.confidence,
                review_required=r.review_required, review_status=r.review_status,
                created_at=r.created_at,
            )
            for r in rows
        ],
    )