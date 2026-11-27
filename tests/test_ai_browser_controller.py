
from unittest.mock import Mock, patch

from agents.browser_execution.browser_tools import BrowserTools
from agents.browser_execution.ai_browser_controller import (
    MAX_AI_STEPS,
    run_ai_browser_task,
)


MOCK_URL = "http://localhost:8000/v1/offers.html"


def make_decision(action, reason="Test decision"):
    return {
        "ok": True,
        "decision": {
            "action": action,
            "reason": reason,
        },
    }


def ai_history(result):
    """Return only AI decisions, excluding cookie events."""
    return [
        entry
        for entry in result["history"]
        if entry["action"] != "cookie_consent"
    ]


def test_controller_completes():
    fake_ai = Mock(
        return_value=make_decision(
            "finish",
            "Enough information collected",
        )
    )

    result = run_ai_browser_task(
        objective="Monitor travel offers",
        url=MOCK_URL,
        decision_function=fake_ai,
    )

    assert result["ok"] is True
    assert result["status"] == "completed"
    assert len(ai_history(result)) == 1
    assert ai_history(result)[0]["action"] == "finish"

    fake_ai.assert_called_once()


def test_controller_requests_human():
    fake_ai = Mock(
        return_value=make_decision(
            "request_human",
            "CAPTCHA detected",
        )
    )

    result = run_ai_browser_task(
        objective="Monitor travel offers",
        url=MOCK_URL,
        decision_function=fake_ai,
    )

    assert result["ok"] is True
    assert result["status"] == "pending_human"
    assert len(ai_history(result)) == 1
    assert ai_history(result)[0]["action"] == "request_human"


def test_controller_stops_at_step_limit():
    fake_ai = Mock(
        return_value=make_decision(
            "inspect_page",
            "Need more information",
        )
    )

    result = run_ai_browser_task(
        objective="Monitor travel offers",
        url=MOCK_URL,
        decision_function=fake_ai,
    )

    assert result["ok"] is False
    assert result["status"] == "max_steps_reached"
    assert len(ai_history(result)) == MAX_AI_STEPS
    assert fake_ai.call_count == MAX_AI_STEPS


def test_controller_handles_ai_error():
    fake_ai = Mock(
        return_value={
            "ok": False,
            "error_type": "ai_model_error",
            "detail": "Simulated API failure",
        }
    )

    result = run_ai_browser_task(
        objective="Monitor travel offers",
        url=MOCK_URL,
        decision_function=fake_ai,
    )

    assert result["ok"] is False
    assert result["status"] == "ai_error"
    assert result["error"] == "Simulated API failure"


def test_controller_rejects_unsupported_ai_action():
    fake_ai = Mock(
        return_value=make_decision(
            "click",
            "Click the purchase button",
        )
    )

    result = run_ai_browser_task(
        objective="Monitor travel offers",
        url=MOCK_URL,
        decision_function=fake_ai,
    )

    assert result["ok"] is False
    assert result["status"] == "invalid_ai_decision"
    assert len(ai_history(result)) == 0

    fake_ai.assert_called_once()


def test_controller_rejects_missing_reason():
    fake_ai = Mock(
        return_value={
            "ok": True,
            "decision": {
                "action": "finish",
            },
        }
    )

    result = run_ai_browser_task(
        objective="Monitor travel offers",
        url=MOCK_URL,
        decision_function=fake_ai,
    )

    assert result["ok"] is False
    assert result["status"] == "invalid_ai_decision"
    assert len(ai_history(result)) == 0


def test_ai_controller_clicks_and_inspects_destination():
    """Verify AI-selected safe navigation and inspection."""

    observations = []

    original_discover = BrowserTools.discover_clickable_elements

    def discover_with_test_link(self):
        self.page.locator("body").evaluate("""
            (body) => {
                if (document.querySelector("#test-offers-link")) {
                    return;
                }

                const link = document.createElement("a");
                link.id = "test-offers-link";
                link.href = "/v1/offers.html";
                link.textContent = "View Offers";
                body.appendChild(link);
            }
        """)

        return original_discover(self)

    def fake_ai_decision(
        objective,
        observation,
        approved_targets=None,
    ):
        observations.append(observation)

        if len(observations) == 1:
            links = [
                item
                for item in observation["clickable_elements"]
                if item["tag"] == "a"
                and "offers" in item["text"].lower()
            ]

            assert links, "No approved offers link was discovered"

            return {
                "ok": True,
                "decision": {
                    "action": "click",
                    "target": links[0]["id"],
                    "reason": "Open the offers link",
                },
            }

        return {
            "ok": True,
            "decision": {
                "action": "finish",
                "reason": "Destination page inspected",
            },
        }

    with patch.object(
        BrowserTools,
        "discover_clickable_elements",
        discover_with_test_link,
    ):
        result = run_ai_browser_task(
            objective="Inspect available offers",
            url=MOCK_URL,
            decision_function=fake_ai_decision,
        )

    assert result["ok"] is True
    assert result["status"] == "completed"
    assert len(observations) == 2

    actions = ai_history(result)

    assert len(actions) == 2
    assert actions[0]["action"] == "click"
    assert actions[0]["click_ok"] is True
    assert actions[1]["action"] == "finish"


def test_controller_handles_cookies_before_ai():
    """Verify cookie rejection happens before the AI decision."""

    fake_ai = Mock(
        return_value=make_decision(
            "finish",
            "Offers inspected successfully",
        )
    )

    result = run_ai_browser_task(
        objective="Monitor travel offers",
        url=MOCK_URL,
        decision_function=fake_ai,
    )

    assert result["ok"] is True
    assert result["status"] == "completed"

    assert len(result["history"]) == 2

    assert result["history"][0]["action"] == "cookie_consent"
    assert result["history"][0]["choice"] == "reject"

    assert result["history"][1]["action"] == "finish"

    fake_ai.assert_called_once()

    observation = fake_ai.call_args.kwargs["observation"]

    assert "Goa Year-End Escape" in observation["visible_text"]


def test_controller_requests_human_for_login():
    """AI receives login page information and requests help."""

    def fake_ai(objective, observation, approved_targets=None):
        assert "Sign in required" in observation["visible_text"]
        assert "Authentication is required" in observation["visible_text"]

        return make_decision(
            "request_human",
            "Login authentication requires human assistance",
        )

    result = run_ai_browser_task(
        objective="Inspect the protected partner dashboard",
        url="http://localhost:8000/v1/login.html",
        decision_function=fake_ai,
    )

    assert result["ok"] is True
    assert result["status"] == "pending_human"
    assert ai_history(result)[0]["action"] == "request_human"


def test_controller_requests_human_for_captcha():
    """AI receives CAPTCHA information and requests help."""

    def fake_ai(objective, observation, approved_targets=None):
        assert "CAPTCHA verification is required" in observation["visible_text"]
        assert "security verification" in observation["visible_text"].lower()

        return make_decision(
            "request_human",
            "CAPTCHA verification requires a human",
        )

    result = run_ai_browser_task(
        objective="Inspect the protected travel page",
        url="http://localhost:8000/v1/captcha.html",
        decision_function=fake_ai,
    )

    assert result["ok"] is True
    assert result["status"] == "pending_human"
    assert ai_history(result)[0]["action"] == "request_human"
