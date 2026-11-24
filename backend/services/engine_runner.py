"""Runs the workflow engine for one run and saves what it returns into the database.

Flow:  POST /api/runs  (creates the run)  ->  POST /api/runs/{id}/execute  (this file does the work)

The engine (agents/) does the browsing, extraction and comparison. The AI layer (Yash's code)
then reasons about the changes and writes the final summary. This file moves everything into
the tables, one state at a time. It calls the SAME functions the API endpoints use, so every
rule (allowed state moves, step log, run_logs) still applies.
"""
import json
import sys
from pathlib import Path

from fastapi import HTTPException

# The engine lives in <repo root>/agents, one folder above backend/
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from agents.llm.reasoning_completion import (  # noqa: E402
    evaluate_reasoning,
    generate_completion_summary,
)
from agents.run import run_workflow  # noqa: E402  (needs the path line above)
from services.ai_logging import call_and_log  # noqa: E402
from api.compare import CompareRequest, save_changes  # noqa: E402
from api.extract import ExtractRequest, extract  # noqa: E402
from api.runs import update_state  # noqa: E402
from database.ai_models import AiRunResult  # noqa: E402
from database.db import SessionLocal  # noqa: E402
from database.models import Plan, Run  # noqa: E402
from schemas import RunStateUpdate  # noqa: E402


def find_target(plan):
    """A plan says what to run through ONE step that has a 'workflow' and a 'url', e.g.
    {"action": "open_page", "workflow": "offers", "url": "http://localhost:8000/v2/offers.html"}"""
    for step in json.loads(plan.steps):
        if isinstance(step, dict) and step.get("workflow") and step.get("url"):
            return step["workflow"], step["url"]
    return None, None


def _move(db, run_id, state, message="", summary=""):
    update_state(run_id, RunStateUpdate(state=state, message=message, summary=summary), db)


def _fail(db, run_id, reason):
    try:
        _move(db, run_id, "failed", reason)
    except HTTPException:
        pass  # the run had already finished, so there is nothing left to mark


def _ai_error(out):
    return f"{out.get('error_type', 'ai_error')}: {out.get('detail', '')}"


def _save_ai_result(db, run_id, reasoning, completion, report_text, final_status):
    """Stores what the AI decided. A problem here must never break the run."""
    try:
        db.add(AiRunResult(
            run_id=run_id,
            reasoning=json.dumps(reasoning, default=str),
            completion=json.dumps(completion, default=str),
            report_text=report_text,
            final_status=final_status,
        ))
        db.commit()
    except Exception:
        db.rollback()


def execute_run(run_id: int):
    """Runs in the background. Uses its own database session, because the request that
    started it has already finished."""
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        workflow, url = find_target(db.get(Plan, run.plan_id))
        if not workflow:
            _fail(db, run_id, "The plan has no step with a 'workflow' and a 'url'")
            return

        result = run_workflow(workflow, url, run_id=run_id)  # the browser work happens here
        if result["state"] == "failed":
            _fail(db, run_id, f"{result['error_type']}: {result['detail']}")
            return

        _move(db, run_id, "extracting", f"Engine read {len(result['records'])} records from {url}")
        extract(ExtractRequest(**result["batch"]), db)

        if result["baseline"]:
            _move(db, run_id, "completed", "Baseline saved, nothing to compare yet",
                  summary="Baseline saved. Run this workflow again to see changes.")
            return

        _move(db, run_id, "comparing", f"Comparing with the previous run ({len(result['changes'])} items)")
        save_changes(CompareRequest(**result["change_batch"]), db)

        # ---------- AI reasoning ----------
        _move(db, run_id, "reasoning", "AI is evaluating the detected changes")
        reasoning_out = call_and_log(
            db, "reasoning", evaluate_reasoning, run_id=run_id,
            workflow=workflow, url=url,
            current_records=result["records"],
            previous_records=result.get("previous_records", []),
            detected_changes=result["changes"],
        )
        if not reasoning_out.get("ok"):
            # Browsing and comparison worked, so keep the engine's own report and ask a human to review
            _move(db, run_id, "pending_review",
                  f"AI reasoning failed: {_ai_error(reasoning_out)}", summary=result["report"])
            return

        # ---------- AI completion summary ----------
        completion_out = call_and_log(
            db, "completion", generate_completion_summary, run_id=run_id,
            workflow=workflow, url=url,
            reasoning_data=reasoning_out["reasoning"],
            detected_changes=result["changes"],
        )
        if not completion_out.get("ok"):
            # keep the reasoning we already have, so it is not lost
            _save_ai_result(db, run_id, reasoning_out["reasoning"], {}, result["report"], "pending_review")
            _move(db, run_id, "pending_review",
                  f"AI completion failed: {_ai_error(completion_out)}", summary=result["report"])
            return

        # completion_out["status"] is "completed" or "pending_review"
        _save_ai_result(db, run_id, reasoning_out["reasoning"], completion_out["completion"],
                        completion_out["report_text"], completion_out["status"])
        _move(db, run_id, completion_out["status"], "AI summary ready",
              summary=completion_out["report_text"])

    except Exception as e:  # anything unexpected becomes a visible failure, never a silent one
        db.rollback()
        _fail(db, run_id, f"unexpected_error: {e}")
    finally:
        db.close()