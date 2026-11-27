
from unittest.mock import patch

from agents.browser_execution.ai_browser_decision import (
    BrowserDecision,
    decide_next_browser_action,
)


def mock_ai_response(action, reason):
    return {
        "ok": True,
        "data": BrowserDecision(
            action=action,
            reason=reason,
        ),
    }


@patch(
    "agents.browser_execution.ai_browser_decision.call_deepseek_structured"
)
def test_ai_finishes_when_information_is_available(mock_call):
    mock_call.return_value = mock_ai_response(
        "finish",
        "The page contains the requested offers.",
    )

    result = decide_next_browser_action(
        objective="Monitor competitor offers",
        observation={
            "url": "http://localhost:8000/v1/offers.html",
            "visible_text": "Goa Holiday Offer - 15% off",
        },
    )

    assert result["ok"] is True
    assert result["decision"]["action"] == "finish"
    mock_call.assert_called_once()


@patch(
    "agents.browser_execution.ai_browser_decision.call_deepseek_structured"
)
def test_ai_requests_human_for_captcha(mock_call):
    mock_call.return_value = mock_ai_response(
        "request_human",
        "CAPTCHA requires human intervention.",
    )

    result = decide_next_browser_action(
        objective="Monitor offers",
        observation={
            "visible_text": "Please complete the CAPTCHA",
        },
    )

    assert result["ok"] is True
    assert result["decision"]["action"] == "request_human"


@patch(
    "agents.browser_execution.ai_browser_decision.call_deepseek_structured"
)
def test_ai_can_request_inspection(mock_call):
    mock_call.return_value = mock_ai_response(
        "inspect_page",
        "More page information is needed.",
    )

    result = decide_next_browser_action(
        objective="Monitor offers",
        observation={"visible_text": "Loading offers..."},
    )

    assert result["ok"] is True
    assert result["decision"]["action"] == "inspect_page"


@patch(
    "agents.browser_execution.ai_browser_decision.call_deepseek_structured"
)
def test_ai_error_is_handled(mock_call):
    mock_call.return_value = {
        "ok": False,
        "error_type": "ai_model_error",
        "detail": "API request failed",
    }

    result = decide_next_browser_action(
        objective="Monitor offers",
        observation={"visible_text": "Offers"},
    )

    assert result["ok"] is False
    assert result["error_type"] == "ai_model_error"

#whether DeepSeek's simulated click decision is accepted only when it selects a valid discovered target.

from unittest.mock import patch

from agents.browser_execution.ai_browser_decision import (
    decide_next_browser_action,
    BrowserDecision,
)


def test_ai_accepts_approved_click():
    fake_decision = BrowserDecision(
        action="click",
        target="element_2",
        reason="Open the hotels page",
    )

    with patch(
        "agents.browser_execution.ai_browser_decision."
        "call_deepseek_structured",
        return_value={
            "ok": True,
            "data": fake_decision,
        },
    ):
        result = decide_next_browser_action(
            objective="Find hotel offers",
            observation={
                "clickable_elements": [
                    {
                        "id": "element_2",
                        "tag": "a",
                        "text": "View Hotels",
                    }
                ]
            },
            approved_targets=["element_2"],
        )

    assert result["ok"] is True
    assert result["decision"]["action"] == "click"
    assert result["decision"]["target"] == "element_2"


def test_ai_rejects_unapproved_click():
    fake_decision = BrowserDecision(
        action="click",
        target="element_99",
        reason="Open an unknown link",
    )

    with patch(
        "agents.browser_execution.ai_browser_decision."
        "call_deepseek_structured",
        return_value={
            "ok": True,
            "data": fake_decision,
        },
    ):
        result = decide_next_browser_action(
            objective="Find hotel offers",
            observation={
                "clickable_elements": [
                    {
                        "id": "element_2",
                        "tag": "a",
                        "text": "View Hotels",
                    }
                ]
            },
            approved_targets=["element_2"],
        )

    assert result["ok"] is False
    assert result["error_type"] == "invalid_browser_action"
