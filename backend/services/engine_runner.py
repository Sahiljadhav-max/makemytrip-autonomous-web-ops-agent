"""Runs the workflow engine for one run and saves what it returns into the database.

Flow:  POST /api/runs  (creates the run)  ->  POST /api/runs/{id}/execute  (this file does the work)

The engine (agents/) does the browsing, extraction and comparison. This file only moves the
engine's output into the tables, one state at a time. It calls the SAME functions the API
endpoints use, so every rule (allowed state moves, step log, run_logs) still applies.
"""
import json
import sys
from pathlib import Path

from fastapi import HTTPException

# The engine lives in <repo root>/agents, one folder above backend/
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from agents.run import run_workflow  # noqa: E402  (needs the path line above)
from api.compare import CompareRequest, save_changes  # noqa: E402
from api.extract import ExtractRequest, extract  # noqa: E402
from api.runs import update_state  # noqa: E402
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
        _move(db, run_id, result["state"], "Comparison finished", summary=result["report"])

    except Exception as e:  # anything unexpected becomes a visible failure, never a silent one
        db.rollback()
        _fail(db, run_id, f"unexpected_error: {e}")
    finally:
        db.close()
