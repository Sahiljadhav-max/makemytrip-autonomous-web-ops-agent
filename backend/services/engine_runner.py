"""Execute AI workflows and persist results through backend APIs."""

import json
import sys
from pathlib import Path

from fastapi import HTTPException

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from agents.browser_execution.ai_workflow_adapter import run_ai_workflow
from agents.snapshot import save_snapshot
from agents.llm.reasoning_completion import (
    evaluate_reasoning,
    generate_completion_summary,
)
from services.ai_logging import call_and_log
from services.auth_pause import register, unregister
from api.compare import CompareRequest, save_changes
from api.extract import ExtractRequest, extract
from api.runs import update_state
from database.ai_models import AiRunResult
from database.db import SessionLocal
from database.models import Comparison, Plan, Run, Task
from schemas import RunStateUpdate


def find_target(plan):
    """Get the workflow and URL from a plan."""
    if plan is None:
        return None, None

    for step in json.loads(plan.steps):
        if isinstance(step, dict) and step.get("workflow") and step.get("url"):
            return step["workflow"], step["url"]
    return None, None


def _move(db, run_id, state, message="", summary=""):
    update_state(
        run_id,
        RunStateUpdate(state=state, message=message, summary=summary),
        db,
    )


def _fail(db, run_id, reason):
    try:
        _move(db, run_id, "failed", reason)
    except HTTPException:
        pass


def _ai_error(out):
    return f"{out.get('error_type', 'ai_error')}: {out.get('detail', out.get('error', ''))}"


def _count_pending(db, run_id):
    """Count findings still waiting for human review."""
    return (
        db.query(Comparison)
        .filter(
            Comparison.run_id == run_id,
            Comparison.review_status == "pending",
        )
        .count()
    )


def _save_ai_result(db, run_id, reasoning, completion, report_text, final_status):
    """Store AI reasoning and completion results without breaking the run."""
    try:
        db.add(
            AiRunResult(
                run_id=run_id,
                reasoning=json.dumps(reasoning, default=str),
                completion=json.dumps(completion, default=str),
                report_text=report_text,
                final_status=final_status,
            )
        )
        db.commit()
    except Exception:
        db.rollback()


def execute_run(run_id: int):
    """Execute an AI workflow using a separate database session."""
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is None:
            return

        task = db.get(Task, run.task_id)
        if task is None:
            _fail(db, run_id, "Task not found")
            return

        plan = db.get(Plan, run.plan_id)
        workflow, url = find_target(plan)
        if not workflow:
            _fail(db, run_id, "The plan has no valid workflow and URL")
            return

        # In-memory event; Playwright stays alive on this worker thread.
        def pause_for_auth(reason):
            event = register(run_id)
            try:
                _move(db, run_id, "waiting_auth", reason)
                return event.wait(timeout=900)  # 15 minutes maximum
            finally:
                unregister(run_id, event)

        # AI browser execution and extraction/comparison preparation.
        result = run_ai_workflow(
            workflow_name=workflow,
            objective=task.objective,
            url=url,
            run_id=run_id,
            auth_pause=pause_for_auth,
        )
        if result["state"] == "failed":
            _fail(db, run_id, f"{result['error_type']}: {result['detail']}")
            return

        # Resume the ordinary workflow after verified authentication.
        if db.get(Run, run_id).state == "waiting_auth":
            _move(db, run_id, "running", "Authentication verified; continuing run")

        # Extraction.
        _move(db, run_id, "extracting", f"AI extracted {len(result['records'])} records")
        extract(ExtractRequest(**result["batch"]), db)

        # Baseline: save only after backend extraction and state transition succeed.
        if result["baseline"]:
            _move(
                db,
                run_id,
                "completed",
                "Baseline extracted successfully",
                summary="Baseline extracted. Run this workflow again to detect changes.",
            )
            save_snapshot(result["records"], workflow=workflow)
            return

        # Comparison.
        _move(db, run_id, "comparing", f"Detected {len(result['changes'])} change(s)")
        save_changes(CompareRequest(**result["change_batch"]), db)

        # AI reasoning.
        _move(db, run_id, "reasoning", "AI is evaluating detected changes")
        reasoning_out = call_and_log(
            db,
            "reasoning",
            evaluate_reasoning,
            run_id=run_id,
            workflow=workflow,
            url=result["url"],
            current_records=result["records"],
            previous_records=result["previous_records"],
            detected_changes=result["changes"],
        )
        if not reasoning_out.get("ok"):
            _move(
                db,
                run_id,
                "pending_review",
                f"AI reasoning failed: {_ai_error(reasoning_out)}",
                summary=result["report"] or "",
            )
            save_snapshot(result["records"], workflow=workflow)
            return

        reasoning_data = reasoning_out["reasoning"]

        # AI completion.
        completion_out = call_and_log(
            db,
            "completion",
            generate_completion_summary,
            run_id=run_id,
            workflow=workflow,
            url=result["url"],
            reasoning_data=reasoning_data,
            detected_changes=result["changes"],
        )
        if not completion_out.get("ok"):
            _save_ai_result(
                db, run_id, reasoning_data, {}, result["report"] or "", "pending_review"
            )
            _move(
                db,
                run_id,
                "pending_review",
                f"AI completion failed: {_ai_error(completion_out)}",
                summary=result["report"] or "",
            )
            save_snapshot(result["records"], workflow=workflow)
            return

        # Preserve human-review protection from backend v3.1.
        final_status = completion_out["status"]
        message = "AI summary ready"
        pending = _count_pending(db, run_id)
        if final_status == "completed" and pending > 0:
            final_status = "pending_review"
            message = f"{pending} finding(s) still require human review"

        if reasoning_data.get("requires_human_review"):
            final_status = "pending_review"
            message = "AI requested human review"

        _save_ai_result(
            db,
            run_id,
            reasoning_data,
            completion_out["completion"],
            completion_out["report_text"],
            final_status,
        )
        _move(
            db,
            run_id,
            final_status,
            message,
            summary=completion_out["report_text"],
        )
        save_snapshot(result["records"], workflow=workflow)

    except Exception as exc:
        db.rollback()
        _fail(db, run_id, f"unexpected_error: {exc}")
    finally:
        db.close()
