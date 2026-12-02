
from agents.browser_execution.action_validator import validate_action
from agents.browser_execution.browser_tools import BrowserTools
from agents.browser_execution.auth_session import authenticate, save_session
from agents.browser_execution.auth_detection import classify_auth_page
from agents.browser_execution.ai_browser_decision import (
    decide_next_browser_action,
)


MAX_AI_STEPS = 10


def run_ai_browser_task(
    objective: str,
    url: str,
    decision_function=None,
    auth_pause=None,
) -> dict:
    """Run a bounded AI browser loop with safe link navigation."""

    if decision_function is None:
        decision_function = decide_next_browser_action

    history = []

    with BrowserTools() as browser:
        browser.restore_auth(url)
        navigation = browser.navigate(url)

        if not navigation["ok"]:
            return {
                "ok": False,
                "status": "navigation_failed",
                "history": history,
                "error": navigation["error"],
            }

        def ensure_authenticated():
            """Handle auth at entry and after AI navigation, without involving the LLM."""
            auth = authenticate(browser, url)
            if auth["ok"]:
                return None
            if auth_pause is None:
                return {
                    "ok": False, "status": "authentication_required",
                    "auth_page": auth.get("auth_page"), "history": history,
                    "error": auth.get("reason", "Authentication required"),
                }
            # Playwright stays open while the human signs up or logs in.
            if not auth_pause(auth.get("reason", "Authentication required")):
                return {
                    "ok": False, "status": "authentication_timeout",
                    "history": history, "error": "Human authentication timed out",
                }
            # Continue is only a signal: re-open the approved entry point and
            # verify that the site's gate no longer redirects to authentication.
            # Signup/login sets this flag in the *same* Playwright context.
            # Check it before navigation so a redirect cannot obscure the result.
            try:
                browser.page.wait_for_function(
                    "() => localStorage.getItem('skynest_authenticated') === 'true'",
                    timeout=5000,
                )
            except Exception:
                return {
                    "ok": False, "status": "authentication_required",
                    "history": history,
                    "error": "Signup/login was not completed in the agent's browser",
                }

            navigation = browser.navigate(url)
            if not navigation["ok"]:
                return {
                    "ok": False, "status": "authentication_required",
                    "history": history, "error": "Could not reopen the website entry page",
                }
            # Wait for the mock homepage itself, not just domcontentloaded.
            # A JS auth redirect can happen after Playwright's goto returns.
            try:
                browser.page.locator('nav[aria-label="Main navigation"]').wait_for(
                    state="visible", timeout=5000
                )
                browser.page.wait_for_function(
                    "() => localStorage.getItem('skynest_authenticated') === 'true'",
                    timeout=5000,
                )
                if classify_auth_page(browser.page) != "PUBLIC":
                    raise ValueError("Still on an authentication page")
            except Exception:
                return {
                    "ok": False, "status": "authentication_required",
                    "history": history,
                    "error": "Login was not verified on the website entry page",
                }
            save_session(browser.page.context, url)
            return None

        auth_error = ensure_authenticated()
        if auth_error is not None:
            return auth_error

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

            

            validation = validate_action(
                action_payload,
                approved_targets=approved_targets,
            )

            if not validation["valid"] and action == "click":
                # Give the model one correction attempt; never expand the allowlist.
                correction_observation = dict(observation)
                correction_observation["target_selection_error"] = (
                    f"Your previous click target {decision.get('target')!r} "
                    f"was rejected: {validation['reason']}. "
                    f"For click, target MUST be exactly one of these IDs: "
                    f"{approved_targets!r}. Do not use link text, URLs, or CSS "
                    "selectors. If no suitable ID exists, inspect the page."
                )
                retry = decision_function(
                    objective=objective,
                    observation=correction_observation,
                    approved_targets=approved_targets,
                )
                if isinstance(retry, dict) and retry.get("ok") and isinstance(retry.get("decision"), dict):
                    candidate = retry["decision"]
                    candidate_action = candidate.get("action")
                    candidate_reason = candidate.get("reason")
                    if (candidate_action in {"click", "inspect_page", "finish"}
                            and isinstance(candidate_reason, str) and candidate_reason.strip()):
                        candidate_payload = {"action": candidate_action}
                        if candidate_action == "click":
                            candidate_payload["target"] = candidate.get("target")
                        candidate_validation = validate_action(
                            candidate_payload, approved_targets=approved_targets
                        )
                        if candidate_validation["valid"]:
                            decision = candidate
                            action = candidate_action
                            reason = candidate_reason
                            validation = candidate_validation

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

                # The clicked page may redirect to signup/login. Never send
                # authentication forms or passwords to the AI decision function.
                auth_error = ensure_authenticated()
                if auth_error is not None:
                    return auth_error

                # Next iteration inspects the authenticated page.
                continue

            history.append(history_entry)

            if action == "finish":
                auth_error = ensure_authenticated()
                if auth_error is not None:
                    return auth_error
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

            if action == "inspect_page":
                continue

    return {
        "ok": False,
        "status": "max_steps_reached",
        "history": history,
    }
