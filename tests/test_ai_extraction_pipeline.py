
from agents.browser_execution.ai_extraction_pipeline import (
    run_ai_extraction,
)


def mock_ai_decision(objective, observation, approved_targets):
    return {
        "ok": True,
        "decision": {
            "action": "finish",
            "reason": "The requested page is available.",
            "target": None,
        },
    }


def test_all_workflows():
    for workflow in ("offers", "hotels", "campaigns"):
        result = run_ai_extraction(
            workflow_name=workflow,
            objective=f"Extract {workflow} information",
            url=f"http://localhost:8000/v1/{workflow}.html",
            decision_function=mock_ai_decision,
        )

        assert result["ok"] is True, result
        assert result["status"] == "completed"
        assert result["workflow"] == workflow
        assert result["record_count"] > 0
        assert len(result["records"]) == result["record_count"]

        print(f"{workflow}: {result['record_count']} records — PASSED")


def test_unknown_workflow():
    result = run_ai_extraction(
        workflow_name="unknown",
        objective="Extract information",
        url="http://localhost:8000/v1/offers.html",
        decision_function=mock_ai_decision,
    )

    assert result["ok"] is False
    assert result["status"] == "unknown_workflow"

    print("Unknown workflow rejection — PASSED")


def test_navigation_then_extraction():
    """Simulate AI navigating from Hotels to Offers."""

    decisions = []

    def mock_navigation_ai(objective, observation, approved_targets):
        current_url = observation["url"]

        if current_url.endswith("/hotels.html"):
            offers_link = next(
                (
                    item["id"]
                    for item in observation["clickable_elements"]
                    if item["tag"] == "a"
                    and item["text"].strip().lower() == "offers"
                    and item["id"] in approved_targets
                ),
                None,
            )

            assert offers_link is not None, "Offers link not found"

            decisions.append("click")

            return {
                "ok": True,
                "decision": {
                    "action": "click",
                    "reason": "Navigate to the offers page.",
                    "target": offers_link,
                },
            }

        decisions.append("finish")

        return {
            "ok": True,
            "decision": {
                "action": "finish",
                "reason": "Offers page is available.",
                "target": None,
            },
        }

    result = run_ai_extraction(
        workflow_name="offers",
        objective="Find and extract available travel offers",
        url="http://localhost:8000/v1/hotels.html",
        decision_function=mock_navigation_ai,
    )

    assert result["ok"] is True, result
    assert result["status"] == "completed"
    assert result["final_url"].endswith("/offers.html")
    assert result["record_count"] == 5
    assert decisions == ["click", "finish"]

    print("Navigation → Extraction — PASSED")
    print("Final URL:", result["final_url"])
    print("Offers extracted:", result["record_count"])


if __name__ == "__main__":
    test_all_workflows()
    test_unknown_workflow()
    test_navigation_then_extraction()
