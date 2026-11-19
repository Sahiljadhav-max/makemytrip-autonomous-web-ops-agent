from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import ExtractedRecord, Feedback, Run

router = APIRouter(prefix="/api/stats", tags=["stats"])


class StatsOut(BaseModel):
    runs_total: int
    runs_per_state: dict[str, int]
    runs_per_failure_reason: dict[str, int]
    records_total: int
    records_needs_review: int
    needs_review_share: float
    feedback_per_decision: dict[str, int]


@router.get("", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)):
    state_rows = db.query(Run.state, func.count(Run.id)).group_by(Run.state).all()
    runs_per_state = {state: count for state, count in state_rows}

    reason_rows = (
        db.query(Run.failure_reason, func.count(Run.id))
        .filter(Run.state == "failed", Run.failure_reason != "")
        .group_by(Run.failure_reason)
        .all()
    )
    runs_per_failure_reason = {reason: count for reason, count in reason_rows}

    records_total = db.query(func.count(ExtractedRecord.id)).scalar() or 0
    records_needs_review = (
        db.query(func.count(ExtractedRecord.id))
        .filter(ExtractedRecord.needs_review.is_(True))
        .scalar()
        or 0
    )
    share = round(records_needs_review / records_total, 3) if records_total else 0.0

    feedback_per_decision = {"accepted": 0, "rejected": 0, "corrected": 0}
    decision_rows = db.query(Feedback.decision, func.count(Feedback.id)).group_by(Feedback.decision).all()
    for decision, count in decision_rows:
        feedback_per_decision[decision] = count

    return StatsOut(
        runs_total=sum(runs_per_state.values()),
        runs_per_state=runs_per_state,
        runs_per_failure_reason=runs_per_failure_reason,
        records_total=records_total,
        records_needs_review=records_needs_review,
        needs_review_share=share,
        feedback_per_decision=feedback_per_decision,
    )