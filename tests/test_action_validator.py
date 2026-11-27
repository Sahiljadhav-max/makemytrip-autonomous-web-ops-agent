
from agents.browser_execution.action_validator import validate_action


def test_allowed_navigation():
    result = validate_action({
        "action": "navigate",
        "url": "http://localhost:8000/v1/offers.html"
    })
    assert result["valid"] is True


def test_blocked_domain():
    result = validate_action({
        "action": "navigate",
        "url": "https://unapproved-example.com"
    })
    assert result["valid"] is False


def test_blocked_file_url():
    result = validate_action({
        "action": "navigate",
        "url": "file:///C:/Users/test/secret.txt"
    })
    assert result["valid"] is False


def test_unsupported_action():
    result = validate_action({
        "action": "delete_file"
    })
    assert result["valid"] is False


def test_click_without_target():
    result = validate_action({
        "action": "click"
    })
    assert result["valid"] is False


def test_excessive_wait():
    result = validate_action({
        "action": "wait",
        "seconds": 60
    })
    assert result["valid"] is False


def test_click_approved_target():
    result = validate_action(
        {"action": "click", "target": "cookie-reject"},
        approved_targets={"cookie-reject"}
    )
    assert result["valid"] is True


def test_click_unapproved_target():
    result = validate_action(
        {"action": "click", "target": "delete-account"},
        approved_targets={"cookie-reject"}
    )
    assert result["valid"] is False


def test_click_without_approved_targets():
    result = validate_action({
        "action": "click",
        "target": "cookie-reject"
    })
    assert result["valid"] is False


def test_block_local_backend_port():
    result = validate_action({
        "action": "navigate",
        "url": "http://localhost:8001/docs"
    })
    assert result["valid"] is False


def test_block_unexpected_parameters():
    result = validate_action({
        "action": "inspect_page",
        "command": "delete"
    })
    assert result["valid"] is False


def test_block_invalid_scroll():
    result = validate_action({
        "action": "scroll",
        "direction": "sideways"
    })
    assert result["valid"] is False


def test_human_request_requires_reason():
    result = validate_action({
        "action": "request_human"
    })
    assert result["valid"] is False
