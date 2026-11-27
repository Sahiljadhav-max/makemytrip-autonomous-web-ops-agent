
from urllib.parse import urlparse

from agents import config


ALLOWED_ACTIONS = {
    "navigate",
    "inspect_page",
    "click",
    "scroll",
    "wait",
    "extract",
    "finish",
    "request_human",
}

ACTION_FIELDS = {
    "navigate": {"action", "url"},
    "inspect_page": {"action"},
    "click": {"action", "target"},
    "scroll": {"action", "direction"},
    "wait": {"action", "seconds"},
    "extract": {"action"},
    "finish": {"action"},
    "request_human": {"action", "reason"},
}


def validate_action(
    action_data: dict,
    approved_targets=None,
) -> dict:
    """Validate an AI-requested browser action."""

    def reject(reason):
        return {"valid": False, "reason": reason}

    if not isinstance(action_data, dict):
        return reject("Action must be a dictionary")

    action = action_data.get("action")

    if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
        return reject("Unsupported action")

    unexpected = set(action_data) - ACTION_FIELDS[action]
    if unexpected:
        return reject("Unexpected action parameters")

    if action == "navigate":
        url = action_data.get("url")

        if not isinstance(url, str) or not url.strip():
            return reject("Missing or invalid URL")

        try:
            parsed = urlparse(url)
            port = parsed.port
        except ValueError:
            return reject("Malformed URL")

        if parsed.scheme not in {"http", "https"}:
            return reject("Only HTTP/HTTPS URLs are allowed")

        if (
            not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            return reject("Invalid URL")

        hostname = parsed.hostname.lower()

        if hostname not in config.allowed_domains():
            return reject("Domain is not allowlisted")

        # Restrict localhost access to the mock-site server.
        if hostname in {"localhost", "127.0.0.1"}:
            if parsed.scheme != "http" or port != 8000:
                return reject("Unapproved local service")

    elif action == "click":
        target = action_data.get("target")

        if not isinstance(target, str) or not target.strip():
            return reject("Click requires a target")

        if not isinstance(approved_targets, (list, tuple, set)):
            return reject("Approved targets are required")

        if target not in approved_targets:
            return reject("Target is not approved")

    elif action == "scroll":
        if action_data.get("direction") not in {"up", "down"}:
            return reject("Invalid scroll direction")

    elif action == "wait":
        seconds = action_data.get("seconds")

        if (
            isinstance(seconds, bool)
            or not isinstance(seconds, (int, float))
            or not 0 <= seconds <= 5
        ):
            return reject("Wait must be between 0 and 5 seconds")

    elif action == "request_human":
        reason = action_data.get("reason")

        if not isinstance(reason, str) or not reason.strip():
            return reject("Human request requires a reason")

    return {
        "valid": True,
        "reason": "Action passed initial validation",
    }
