from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from database.db import get_db
from database.models import Comparison, Feedback, Run
from schemas import FeedbackCreate, FeedbackOut

router = APIRouter(prefix="/api/feedback", tags=["feedback"])

# Allowed decisions (my own choice; the PDF only says accepted, rejected and corrected findings)
DECISIONS = ["accepted", "rejected", "corrected"]


@router.post("", response_model=FeedbackOut, status_code=201)
def create_feedback(payload: FeedbackCreate, db: Session = Depends(get_db)):
    if payload.decision not in DECISIONS:
        raise HTTPException(
            status_code=400,
            detail="decision must be accepted, rejected or corrected",
        )
    run = db.get(Run, payload.run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if payload.comparison_id is not None:
        comparison = db.get(Comparison, payload.comparison_id)
        if comparison is None or comparison.run_id != run.id:
            raise HTTPException(status_code=404, detail="Comparison not found for this run")

    feedback = Feedback(
        run_id=payload.run_id,
        comparison_id=payload.comparison_id,
        reviewer=payload.reviewer,
        decision=payload.decision,
        note=payload.note,
    )
    db.add(feedback)

    # A human decision resolves a run waiting for review.
    if run.state == "pending_review":
        run.state = "completed"
        run.updated_at = datetime.utcnow()
        run.summary = (
            f"{run.summary}\n\n"
            f"Human review completed by {payload.reviewer}. "
            f"Decision: {payload.decision}."
        )

    db.commit()
    db.refresh(feedback)

    return feedback