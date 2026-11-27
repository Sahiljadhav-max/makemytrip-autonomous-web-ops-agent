from agents.workflows.offers import extract
from agents.browser_execution.ai_browser_controller import run_ai_browser_task
from agents.workflows.hotels import extract as extract_hotels
from agents.workflows.campaigns import extract as extract_campaigns


def mock_ai_decision(objective, observation, approved_targets):
    """Simulate DeepSeek deciding that the task is complete."""
    return {
        "ok": True,
        "decision": {
            "action": "finish",
            "reason": "The requested page is available.",
            "target": None,
        },
    }


def test_html_capture():
    result = run_ai_browser_task(
        objective="Inspect available travel offers",
        url="http://localhost:8000/v1/offers.html",
        decision_function=mock_ai_decision,
    )

    assert result["ok"] is True, result
    assert result["status"] == "completed"
    assert result["final_url"] == "http://localhost:8000/v1/offers.html"

    html = result["html"]

    assert isinstance(html, str)
    assert len(html) > 0
    assert "offer-card" in html

    records = extract(html, result["final_url"])

    assert isinstance(records, list)
    assert len(records) > 0, "No offers were extracted"

    for record in records:
        assert record["name"], "Offer name is missing"
        assert record["source_url"] == result["final_url"]
        assert 0 <= record["confidence"] <= 1

    print("Offers extracted:", len(records))
    print("First offer:", records[0]["name"])

    print("\nHTML capture test PASSED")
    print("Final URL:", result["final_url"])
    print("HTML length:", len(html))

def test_other_workflows():
    workflows = [
        ("hotels", extract_hotels, "name"),
        ("campaigns", extract_campaigns, "headline"),
    ]

    for workflow, extractor, required_field in workflows:
        url = f"http://localhost:8000/v1/{workflow}.html"

        result = run_ai_browser_task(
            objective=f"Inspect available {workflow}",
            url=url,
            decision_function=mock_ai_decision,
        )

        assert result["ok"] is True, result
        assert result["status"] == "completed"
        assert result["final_url"] == url

        records = extractor(result["html"], result["final_url"])

        assert isinstance(records, list)
        assert len(records) > 0, f"No {workflow} extracted"

        for record in records:
            assert record[required_field], f"Missing {required_field}"
            assert record["source_url"] == url
            assert 0 <= record["confidence"] <= 1

        print(f"{workflow.capitalize()} extracted:", len(records))
        print("First record:", records[0][required_field])


if __name__ == "__main__":
    test_html_capture()
    test_other_workflows()
