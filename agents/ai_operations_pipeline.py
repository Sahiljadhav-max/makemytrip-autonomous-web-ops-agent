
"""Connect AI browser extraction, comparison, and reasoning."""

from agents.browser_execution.ai_extraction_pipeline import (
    run_ai_extraction,
)
from agents.reasoning_loop.ai_reasoning_pipeline import (
    run_ai_reasoning,
)


def run_ai_operations(
    workflow_name: str,
    objective: str,
    url: str,
    decision_function=None,
    reasoning_function=None,
    completion_function=None,
    extraction_function=None,
    previous_records=None,
) -> dict:
    """Run the complete AI workflow without modifying snapshots or DB."""

    extract = extraction_function or run_ai_extraction

    # Step 1: AI browser navigation and structured extraction
    extraction_result = extract(
        workflow_name=workflow_name,
        objective=objective,
        url=url,
        decision_function=decision_function,
    )

    # Stop if extraction failed or needs human intervention.
    if not extraction_result.get("ok"):
        return extraction_result

    if extraction_result.get("status") != "completed":
        return extraction_result

    records = extraction_result.get("records")
    final_url = extraction_result.get("final_url")

    if not isinstance(records, list) or not records:
        return {
            "ok": False,
            "status": "invalid_extraction_result",
            "error": "Extraction returned no valid records.",
        }

    if not isinstance(final_url, str) or not final_url:
        return {
            "ok": False,
            "status": "invalid_extraction_result",
            "error": "Extraction returned an invalid final URL.",
        }

    # Step 2: Compare records and run AI reasoning
    reasoning_result = run_ai_reasoning(
        workflow_name=workflow_name,
        url=final_url,
        current_records=records,
        previous_records=previous_records,
        reasoning_function=reasoning_function,
        completion_function=completion_function,
    )

    # Preserve the reasoning outcome and browser evidence.
    return {
        **reasoning_result,
        "workflow": workflow_name,
        "final_url": final_url,
        "record_count": len(records),
        "history": extraction_result.get("history", []),
    }
