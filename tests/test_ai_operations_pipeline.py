
from agents.ai_operations_pipeline import run_ai_operations


def mock_extraction(
    workflow_name, objective, url, decision_function=None
):
    """Simulate successful AI navigation and extraction."""
    return {
        "ok": True,
        "status": "completed",
        "workflow": workflow_name,
        "final_url": "http://localhost:8000/v1/offers.html",
        "record_count": 1,
        "records": [{
            "name": "Holiday Offer",
            "discount_text": "20% OFF",
            "discount_type": "percent",
            "discount_value": 20,
            "valid_till": "2026-12-31",
            "confidence": 0.95,
        }],
        "history": [
            {"action": "finish", "reason": "Target page found"}
        ],
    }


def mock_reasoning(workflow, url, current, previous, changes):
    assert workflow == "offers"
    assert len(changes) == 1
    assert changes[0]["kind"] == "changed"

    return {
        "ok": True,
        "reasoning": {
            "is_task_complete": True,
            "needs_rerun": False,
            "has_material_change": True,
            "change_category": "new_offer",
            "confidence_score": 0.95,
            "requires_human_review": False,
            "reasoning_trace": "Discount increased from 10% to 20%.",
        },
    }


def mock_completion(workflow, url, reasoning, changes):
    return {
        "ok": True,
        "completion": {
            "executive_summary": "Competitor discount increased.",
            "recommended_actions": ["Review pricing strategy."],
        },
        "report_text": "Competitor discount increased from 10% to 20%.",
        "status": "completed",
    }


def test_ai_operations_pipeline():
    previous_records = [{
        "name": "Holiday Offer",
        "discount_text": "10% OFF",
        "discount_type": "percent",
        "discount_value": 10,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    result = run_ai_operations(
        workflow_name="offers",
        objective="Monitor competitor travel offers",
        url="http://localhost:8000/v1/offers.html",
        extraction_function=mock_extraction,
        reasoning_function=mock_reasoning,
        completion_function=mock_completion,
        previous_records=previous_records,
    )

    assert result["ok"] is True
    assert result["status"] == "completed"
    assert result["record_count"] == 1
    assert len(result["changes"]) == 1
    assert result["changes"][0]["kind"] == "changed"
    assert result["reasoning"]["has_material_change"] is True
    assert "Competitor discount increased" in result["report"]
    assert len(result["history"]) == 1

    print("AI OPERATIONS PIPELINE TEST PASSED")


def test_browser_failure():
    def failed_extraction(
        workflow_name, objective, url, decision_function=None
    ):
        return {
            "ok": False,
            "status": "navigation_failed",
            "error": "Simulated browser failure",
        }

    result = run_ai_operations(
        workflow_name="offers",
        objective="Monitor competitor offers",
        url="http://localhost:8000/v1/offers.html",
        extraction_function=failed_extraction,
    )

    assert result["ok"] is False
    assert result["status"] == "navigation_failed"
    assert result["error"] == "Simulated browser failure"

    print("BROWSER FAILURE TEST PASSED")


def test_human_intervention():
    def human_review_extraction(
        workflow_name, objective, url, decision_function=None
    ):
        return {
            "ok": True,
            "status": "human_required",
            "history": [{
                "action": "request_human",
                "reason": "Login required",
            }],
        }

    result = run_ai_operations(
        workflow_name="offers",
        objective="Monitor competitor offers",
        url="http://localhost:8000/v1/login.html",
        extraction_function=human_review_extraction,
    )

    assert result["ok"] is True
    assert result["status"] == "human_required"
    assert result["history"][0]["action"] == "request_human"

    print("HUMAN INTERVENTION TEST PASSED")


if __name__ == "__main__":
    test_ai_operations_pipeline()
    test_browser_failure()
    test_human_intervention()
