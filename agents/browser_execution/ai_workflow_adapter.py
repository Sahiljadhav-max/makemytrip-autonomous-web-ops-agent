
"""Adapt AI browser extraction to the existing workflow engine contract."""

from agents.browser_execution.ai_extraction_pipeline import run_ai_extraction
from agents.snapshot import load_snapshot
from agents.workflows import offers, hotels, campaigns
from extraction.schemas.contract import (
    to_contract_batch,
    to_contract_changes,
)

WORKFLOWS = {
    "offers": offers,
    "hotels": hotels,
    "campaigns": campaigns,
}


def run_ai_workflow(
    workflow_name,
    objective,
    url,
    run_id,
    extraction_function=None,
    snapshot_loader=None,
    auth_pause=None,
):
    """Return backend-compatible results without saving snapshots."""

    if workflow_name not in WORKFLOWS:
        return {
            "state": "failed",
            "error_type": "unknown_workflow",
            "detail": f"Unsupported workflow: {workflow_name}",
        }

    extract = extraction_function or run_ai_extraction
    load = snapshot_loader or load_snapshot

    extraction_args = dict(
        workflow_name=workflow_name,
        objective=objective,
        url=url,
    )
    if auth_pause is not None:
        extraction_args["auth_pause"] = auth_pause
    result = extract(**extraction_args)

    if not result.get("ok") or result.get("status") != "completed":
        status = result.get("status", "extraction_failed")
        return {
            "state": "failed",
            "error_type": status,
            "detail": result.get("error", status),
            "history": result.get("history", []),
        }

    records = result.get("records", [])
    final_url = result.get("final_url", url)


    if (
        not isinstance(final_url, str)
        or not final_url.startswith(("http://", "https://"))
    ):
        return {
            "state": "failed",
            "error_type": "invalid_final_url",
            "detail": "AI extraction returned an invalid final URL.",
            "history": result.get("history", []),
        }


    if not isinstance(records, list) or not records:
        return {
            "state": "failed",
            "error_type": "no_records",
            "detail": "AI extraction returned no records.",
        }

    previous = load(workflow_name)
    baseline = previous is None

    try:
        changes = (
            []
            if baseline
            else WORKFLOWS[workflow_name].compare(previous, records)
        )

        report = None
        if not baseline:
            report, _ = WORKFLOWS[workflow_name].summarize(changes)

    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return {
            "state": "failed",
            "error_type": "comparison_failed",
            "detail": str(exc),
            "history": result.get("history", []),
        }

    return {
        "run_id": run_id,
        "workflow": workflow_name,
        "url": final_url,
        "state": "completed",
        "baseline": baseline,
        "records": records,
        "previous_records": previous if previous is not None else [],
        "changes": changes,
        "report": report,
        "history": result.get("history", []),
        "batch": to_contract_batch(run_id, workflow_name, records),
        "change_batch": to_contract_changes(run_id, changes),
    }
