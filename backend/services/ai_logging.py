import json
import os
import time

from sqlalchemy.orm import Session

from database.ai_models import LlmCall


def call_and_log(db: Session, stage: str, fn, run_id: int | None = None, **kwargs) -> dict:
    """Calls one AI function, times it, saves a row in llm_calls, and returns the result.
    Never raises: a crash inside the AI function becomes {"ok": False, ...}."""
    start = time.perf_counter()
    try:
        result = fn(**kwargs)
    except Exception as e:
        result = {"ok": False, "error_type": "ai_unexpected_error", "detail": str(e)}
    duration_ms = int((time.perf_counter() - start) * 1000)

    ok = bool(result.get("ok"))
    try:
        db.add(LlmCall(
            run_id=run_id,
            stage=stage,
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            status="success" if ok else "failed",
            error_type="" if ok else str(result.get("error_type", "")),
            error_detail="" if ok else str(result.get("detail", ""))[:2000],
            prompt=json.dumps(kwargs, default=str)[:4000],
            response=json.dumps(result, default=str)[:4000] if ok else "",
            duration_ms=duration_ms,
        ))
        db.commit()
    except Exception:
        db.rollback()  # a logging problem must never break the run
    return result