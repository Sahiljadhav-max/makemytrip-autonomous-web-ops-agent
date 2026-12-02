
"""Connect AI browser navigation to existing extraction workflows."""

from agents.browser_execution.ai_browser_controller import (
    run_ai_browser_task,
)
from agents.workflows import offers, hotels, campaigns


WORKFLOWS = {
    "offers": offers,
    "hotels": hotels,
    "campaigns": campaigns,
}


def run_ai_extraction(
    workflow_name: str,
    objective: str,
    url: str,
    decision_function=None,
    auth_pause=None,
) -> dict:
    """Navigate with AI, then extract records from the final page."""

    workflow = WORKFLOWS.get(workflow_name)

    if workflow is None:
        return {
            "ok": False,
            "status": "unknown_workflow",
            "error": f"Unsupported workflow: {workflow_name}",
        }

    browser_result = run_ai_browser_task(
        objective=objective,
        url=url,
        decision_function=decision_function,
        auth_pause=auth_pause,
    )

    if not browser_result.get("ok"):
        return browser_result

    # Extract only when browser navigation completed successfully.
    if browser_result.get("status") != "completed":
        return browser_result

    final_url = browser_result.get("final_url")
    html = browser_result.get("html")

    if not isinstance(final_url, str) or not isinstance(html, str):
        return {
            "ok": False,
            "status": "invalid_browser_result",
            "history": browser_result.get("history", []),
            "error": "Browser did not return valid page HTML.",
        }

    try:
        records = workflow.extract(html, final_url)

    except Exception as exc:
        return {
            "ok": False,
            "status": "extraction_failed",
            "history": browser_result.get("history", []),
            "error": type(exc).__name__,
        }

    if not records:
        return {
            "ok": False,
            "status": "no_records",
            "history": browser_result.get("history", []),
            "error": "No records were extracted from the final page.",
        }

    return {
        "ok": True,
        "status": "completed",
        "workflow": workflow_name,
        "final_url": final_url,
        "record_count": len(records),
        "records": records,
        "history": browser_result.get("history", []),
    }
