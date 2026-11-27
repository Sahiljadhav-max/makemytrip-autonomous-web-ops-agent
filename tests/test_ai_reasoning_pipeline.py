
from unittest.mock import patch
from agents.reasoning_loop.ai_reasoning_pipeline import run_ai_reasoning


def mock_reasoning(workflow, url, current, previous, changes):
    return {
        "ok": True,
        "reasoning": {
            "is_task_complete": True,
            "needs_rerun": False,
            "has_material_change": True,
            "change_category": "new_offer",
            "confidence_score": 0.95,
            "requires_human_review": False,
            "reasoning_trace": "Verified changes were detected.",
        },
    }


def mock_completion(workflow, url, reasoning, changes):
    return {
        "ok": True,
        "completion": {
            "executive_summary": "Changes detected successfully.",
            "recommended_actions": ["Review competitor offers."],
        },
        "report_text": "AI Operations Report: Changes detected.",
        "status": "completed",
    }


def test_ai_reasoning_pipeline():
    old = [{
        "name": "Holiday Offer",
        "discount_text": "10% OFF",
        "discount_type": "percent",
        "discount_value": 10,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    new = [{
        "name": "Holiday Offer",
        "discount_text": "20% OFF",
        "discount_type": "percent",
        "discount_value": 20,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    result = run_ai_reasoning(
        workflow_name="offers",
        url="http://localhost:8000/v1/offers.html",
        current_records=new,
        previous_records=old,
        reasoning_function=mock_reasoning,
        completion_function=mock_completion,
    )

    assert result["ok"] is True
    assert result["status"] == "completed"
    assert len(result["changes"]) == 1
    assert result["changes"][0]["kind"] == "changed"
    assert "10% OFF" in result["changes"][0]["detail"]
    assert "20% OFF" in result["changes"][0]["detail"]
    assert result["reasoning"]["requires_human_review"] is False

    print("AI REASONING PIPELINE TEST PASSED")


def test_low_confidence_requires_review():
    old = [{
        "name": "Holiday Offer",
        "discount_text": "10% OFF",
        "discount_type": "percent",
        "discount_value": 10,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    new = [{
        "name": "Holiday Offer",
        "discount_text": "20% OFF",
        "discount_type": "percent",
        "discount_value": 20,
        "valid_till": "2026-12-31",
        "confidence": 0.55,
    }]

    result = run_ai_reasoning(
        workflow_name="offers",
        url="http://localhost:8000/v1/offers.html",
        current_records=new,
        previous_records=old,
        reasoning_function=mock_reasoning,
        completion_function=mock_completion,
    )

    assert result["ok"] is True
    assert result["status"] == "pending_review"
    assert result["reasoning"]["requires_human_review"] is True

    print("LOW CONFIDENCE HUMAN REVIEW TEST PASSED")


def test_baseline_required():
    current = [{
        "name": "Holiday Offer",
        "discount_text": "20% OFF",
        "discount_type": "percent",
        "discount_value": 20,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    def should_not_call_ai(*args, **kwargs):
        raise AssertionError("AI must not run without a baseline")

    # Simulate a missing snapshot without accessing real snapshot data.
    with patch(
        "agents.reasoning_loop.ai_reasoning_pipeline.load_snapshot",
        return_value=None,
    ):
        result = run_ai_reasoning(
            workflow_name="offers",
            url="http://localhost:8000/v1/offers.html",
            current_records=current,
            previous_records=None,
            reasoning_function=should_not_call_ai,
            completion_function=should_not_call_ai,
        )

    assert result["ok"] is True
    assert result["status"] == "baseline_required"
    assert result["baseline"] is True
    assert result["changes"] == []

    print("BASELINE REQUIRED TEST PASSED")


def test_ai_reasoning_failure():
    old = [{
        "name": "Holiday Offer",
        "discount_text": "10% OFF",
        "discount_type": "percent",
        "discount_value": 10,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    new = [{
        "name": "Holiday Offer",
        "discount_text": "20% OFF",
        "discount_type": "percent",
        "discount_value": 20,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    def failed_reasoning(*args, **kwargs):
        return {
            "ok": False,
            "error": "Simulated DeepSeek API failure",
        }

    def should_not_complete(*args, **kwargs):
        raise AssertionError(
            "Completion must not run when AI reasoning fails"
        )

    result = run_ai_reasoning(
        workflow_name="offers",
        url="http://localhost:8000/v1/offers.html",
        current_records=new,
        previous_records=old,
        reasoning_function=failed_reasoning,
        completion_function=should_not_complete,
    )

    assert result["ok"] is False
    assert result["status"] == "reasoning_failed"
    assert result["error"] == "Simulated DeepSeek API failure"

    print("AI REASONING FAILURE TEST PASSED")


def test_ai_completion_failure():
    old = [{
        "name": "Holiday Offer",
        "discount_text": "10% OFF",
        "discount_type": "percent",
        "discount_value": 10,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    new = [{
        "name": "Holiday Offer",
        "discount_text": "20% OFF",
        "discount_type": "percent",
        "discount_value": 20,
        "valid_till": "2026-12-31",
        "confidence": 0.95,
    }]

    def failed_completion(*args, **kwargs):
        return {
            "ok": False,
            "error": "Simulated report generation failure",
        }

    result = run_ai_reasoning(
        workflow_name="offers",
        url="http://localhost:8000/v1/offers.html",
        current_records=new,
        previous_records=old,
        reasoning_function=mock_reasoning,
        completion_function=failed_completion,
    )

    assert result["ok"] is False
    assert result["status"] == "completion_failed"
    assert result["error"] == "Simulated report generation failure"
    assert len(result["changes"]) == 1
    assert result["changes"][0]["kind"] == "changed"

    print("AI COMPLETION FAILURE TEST PASSED")


if __name__ == "__main__":
    test_ai_reasoning_pipeline()
    test_low_confidence_requires_review()
    test_baseline_required()
    test_ai_reasoning_failure()
    test_ai_completion_failure()
