
from agents.browser_execution.action_validator import validate_action
from agents.browser_execution.browser_tools import BrowserTools
from agents.browser_execution.ai_browser_decision import (
    decide_next_browser_action,
)


MAX_AI_STEPS = 3


def run_ai_browser_task(
    objective: str,
    url: str,
    decision_function=None,
) -> dict:
    """Run a bounded AI browser loop with safe link navigation."""

    if decision_function is None:
        decision_function = decide_next_browser_action

    history = []

    with BrowserTools() as browser:
        navigation = browser.navigate(url)

        if not navigation["ok"]:
            return {
                "ok": False,
                "status": "navigation_failed",
                "history": history,
                "error": navigation["error"],
            }

        for step in range(1, MAX_AI_STEPS + 1):

            # Handle the known mock-site cookie popup before AI inspection.
            cookie_overlay = browser.page.locator(
                "#cookie-consent-overlay"
            )

            if cookie_overlay.count() > 0 and cookie_overlay.is_visible():
                consent = browser.handle_cookie_consent("reject")

                if not consent["ok"]:
                    return {
                        "ok": False,
                        "status": "cookie_handling_failed",
                        "history": history,
                        "error": consent["error"],
                    }

                history.append({
                    "step": step,
                    "action": "cookie_consent",
                    "choice": "reject",
                    "url": browser.page.url,
                })

            observation = browser.inspect_page()

            if not observation["ok"]:
                return {
                    "ok": False,
                    "status": "inspection_failed",
                    "history": history,
                    "error": observation["error"],
                }

            # Discover clickable elements on the current page.
            discovery = browser.discover_clickable_elements()

            if not discovery["ok"]:
                return {
                    "ok": False,
                    "status": "discovery_failed",
                    "history": history,
                    "error": discovery["error"],
                }

            observation["clickable_elements"] = discovery["elements"]

            approved_targets = [
                item["id"]
                for item in discovery["elements"]
                if item["tag"] == "a"
            ]

            # Let the AI choose among the approved targets.
            result = decision_function(
                objective=objective,
                observation=observation,
                approved_targets=approved_targets,
            )

            if not isinstance(result, dict) or not result.get("ok"):
                return {
                    "ok": False,
                    "status": "ai_error",
                    "history": history,
                    "error": (
                        result.get("detail", "AI decision failed")
                        if isinstance(result, dict)
                        else "Invalid AI response"
                    ),
                }

            decision = result.get("decision")

            if not isinstance(decision, dict):
                return {
                    "ok": False,
                    "status": "invalid_ai_decision",
                    "history": history,
                    "error": "AI decision must be a dictionary",
                }

            action = decision.get("action")
            reason = decision.get("reason")

            if not isinstance(reason, str) or not reason.strip():
                return {
                    "ok": False,
                    "status": "invalid_ai_decision",
                    "history": history,
                    "error": "AI decision requires a reason",
                }

            if action not in {
                "inspect_page",
                "click",
                "finish",
                "request_human",
            }:
                return {
                    "ok": False,
                    "status": "invalid_ai_decision",
                    "history": history,
                    "error": "Action is not supported by this controller",
                }

            action_payload = {"action": action}

            if action == "click":
                action_payload["target"] = decision.get("target")

            elif action == "request_human":
                action_payload["reason"] = reason

            validation = validate_action(
                action_payload,
                approved_targets=approved_targets,
            )

            if not validation["valid"]:
                return {
                    "ok": False,
                    "status": "invalid_ai_decision",
                    "history": history,
                    "error": validation["reason"],
                }

            history_entry = {
                "step": step,
                "action": action,
                "reason": reason,
                "url": observation["url"],
            }

            if action == "click":
                target_id = decision["target"]

                # BrowserTools independently verifies the target
                # and restricts navigation to approved mock pages.
                click_result = browser.click_target(target_id)

                history_entry["target"] = target_id
                history_entry["click_ok"] = click_result["ok"]

                history.append(history_entry)

                if not click_result["ok"]:
                    return {
                        "ok": False,
                        "status": "click_failed",
                        "history": history,
                        "error": click_result["error"],
                    }

                # Next iteration inspects the newly opened page.
                continue

            history.append(history_entry)

            if action == "finish":
                page_result = browser.get_page_html()

                if not page_result["ok"]:
                    return {
                        "ok": False,
                        "status": "html_capture_failed",
                        "history": history,
                        "error": page_result["error"],
                    }

                return {
                    "ok": True,
                    "status": "completed",
                    "history": history,
                    "final_url": page_result["url"],
                    "html": page_result["html"],
                }

            if action == "request_human":
                return {
                    "ok": True,
                    "status": "pending_human",
                    "history": history,
                }

            if action == "inspect_page":
                continue

    return {
        "ok": False,
        "status": "max_steps_reached",
        "history": history,
    }
