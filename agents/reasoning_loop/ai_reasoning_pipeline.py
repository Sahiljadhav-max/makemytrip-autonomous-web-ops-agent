
from agents.workflows import offers, hotels, campaigns
from agents.snapshot import load_snapshot
from agents.llm.reasoning_completion import (
    evaluate_reasoning,
    generate_completion_summary,
)
from extraction.schemas.contract import NEEDS_REVIEW_BELOW


WORKFLOWS = {
    "offers": offers,
    "hotels": hotels,
    "campaigns": campaigns,
}


def run_ai_reasoning(
    workflow_name: str,
    url: str,
    current_records: list[dict],
    previous_records=None,
    reasoning_function=None,
    completion_function=None,
):
    """Compare verified records and generate AI business insights.

    This function does not write snapshots or modify the database.
    """

    workflow = WORKFLOWS.get(workflow_name)

    if workflow is None:
        return {
            "ok": False,
            "status": "unknown_workflow",
            "error": f"Unsupported workflow: {workflow_name}",
        }

    if not current_records:
        return {
            "ok": False,
            "status": "no_records",
            "error": "No records available for comparison.",
        }

    if previous_records is None:
        previous_records = load_snapshot(workflow_name)

    if previous_records is None:
        return {
            "ok": True,
            "status": "baseline_required",
            "baseline": True,
            "records": current_records,
            "changes": [],
            "message": "No previous snapshot exists. Baseline must be established.",
        }

    try:
        changes = workflow.compare(previous_records, current_records)
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return {
            "ok": False,
            "status": "comparison_failed",
            "error": str(exc),
        }

    reason = reasoning_function or evaluate_reasoning
    complete = completion_function or generate_completion_summary

    reasoning_result = reason(
        workflow_name,
        url,
        current_records,
        previous_records,
        changes,
    )

    if not reasoning_result.get("ok"):
        return {
            "ok": False,
            "status": "reasoning_failed",
            "error": reasoning_result.get("error", "AI reasoning failed"),
            "changes": changes,
        }

    reasoning_data = reasoning_result["reasoning"]

    requires_review = (
        reasoning_data.get("requires_human_review", False)
        or reasoning_data.get("confidence_score", 0) < NEEDS_REVIEW_BELOW
        or any(change["kind"] == "missing_data" for change in changes)
        or any(
            record.get("confidence", 0) < NEEDS_REVIEW_BELOW
            for record in current_records
        )
    )

    reasoning_data["requires_human_review"] = requires_review

    if reasoning_data.get("needs_rerun"):
        return {
            "ok": True,
            "status": "rerun_required",
            "baseline": False,
            "changes": changes,
            "reasoning": reasoning_data,
        }

    completion_result = complete(
        workflow_name,
        url,
        reasoning_data,
        changes,
    )

    if not completion_result.get("ok"):
        return {
            "ok": False,
            "status": "completion_failed",
            "error": completion_result.get("error", "AI completion failed"),
            "changes": changes,
            "reasoning": reasoning_data,
        }

    return {
        "ok": True,
        "status": "pending_review" if requires_review else "completed",
        "baseline": False,
        "workflow": workflow_name,
        "source_url": url,
        "records": current_records,
        "changes": changes,
        "reasoning": reasoning_data,
        "completion": completion_result["completion"],
        "report": completion_result["report_text"],
    }
