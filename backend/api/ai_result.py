import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.ai_models import AiRunResult, LlmCall
from database.db import get_db
from database.models import Run

router = APIRouter(prefix="/api/runs", tags=["ai"])


def _load(text):
    try:
        return json.loads(text or "{}")
    except ValueError:
        return {}


@router.get("/{run_id}/ai")
def get_ai_result(run_id: int, db: Session = Depends(get_db)):
    """Everything the AI did for one run: reasoning, completion, and every model call
    (stage, status, error, duration), so the frontend can show stages and AI errors."""
    if db.get(Run, run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")

    calls = db.query(LlmCall).filter(LlmCall.run_id == run_id).order_by(LlmCall.id).all()
    result = (
        db.query(AiRunResult)
        .filter(AiRunResult.run_id == run_id)
        .order_by(AiRunResult.id.desc())
        .first()
    )
    return {
        "run_id": run_id,
        "ai_available": result is not None,
        "reasoning": _load(result.reasoning) if result else None,
        "completion": _load(result.completion) if result else None,
        "report_text": result.report_text if result else "",
        "final_status": result.final_status if result else "",
        "calls": [
            {
                "stage": c.stage,
                "model": c.model,
                "status": c.status,
                "error_type": c.error_type,
                "error_detail": c.error_detail,
                "duration_ms": c.duration_ms,
                "created_at": c.created_at.isoformat(),
            }
            for c in calls
        ],
    }