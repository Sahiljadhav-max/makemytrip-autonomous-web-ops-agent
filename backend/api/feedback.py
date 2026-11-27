from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from api.runs import add_log
from database.db import get_db
from database.models import Comparison, Feedback, Run, RunLog, Task
from schemas import FeedbackCreate, FeedbackOut

router = APIRouter(prefix="/api/feedback", tags=["feedback"])

# Allowed decisions (my own choice; the PDF only says accepted, rejected and corrected findings)
DECISIONS = ["accepted", "rejected", "corrected"]


def count_pending(db: Session, run_id: int) -> int:
    """How many flagged findings of this run still wait for a human decision."""
    return (
        db.query(Comparison)
        .filter(Comparison.run_id == run_id, Comparison.review_status == "pending")
        .count()
    )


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

    comparison = None
    if payload.comparison_id is not None:
        comparison = db.get(Comparison, payload.comparison_id)
        if comparison is None or comparison.run_id != run.id:
            raise HTTPException(status_code=404, detail="Comparison not found for this run")

    # The decision is always recorded
    feedback = Feedback(
        run_id=payload.run_id,
        comparison_id=payload.comparison_id,
        reviewer=payload.reviewer,
        decision=payload.decision,
        note=payload.note,
    )
    db.add(feedback)

    # A decision on one finding updates only that finding (and only if it was flagged)
    if comparison is not None and comparison.review_required:
        comparison.review_status = payload.decision

    # Make the change visible to the count below
    db.flush()
    pending = count_pending(db, run.id)

    # Does this decision count towards finishing the review?
    # Yes when it is about the whole run (no comparison_id) or about a flagged finding.
    # A decision on a normal (not flagged) finding is saved, but it is unrelated to the review.
    counts_for_review = comparison is None or comparison.review_required

    if run.state == "pending_review":
        if pending > 0:
            run.updated_at = datetime.utcnow()
            message = (
                f"{payload.decision} by {payload.reviewer}; "
                f"{pending} finding(s) still pending review"
            )
        elif not counts_for_review:
            # Nothing is pending, but this decision is about a finding that never needed review,
            # so it must not finish a review that is still waiting for its own decision
            run.updated_at = datetime.utcnow()
            message = (
                f"{payload.decision} by {payload.reviewer} on a finding that did not need review; "
                f"run still waits for a review decision"
            )
        else:
            run.state = "completed"
            run.updated_at = datetime.utcnow()
            run.summary = (
                f"{run.summary}\n\n"
                f"Human review completed by {payload.reviewer}. "
                f"Last decision: {payload.decision}."
            )
            # Keep the task in step with the run (the state endpoint does the same)
            task = db.get(Task, run.task_id)
            if task is not None:
                task.status = "completed"
            message = f"All findings reviewed; run completed by {payload.reviewer}"
        add_log(run, message)
        db.add(RunLog(run_id=run.id, state=run.state, message=message))

    db.commit()
    db.refresh(feedback)

    return feedback