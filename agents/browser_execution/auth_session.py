"""Local mock-site authentication. Never send secrets to the LLM."""
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

# Resolve configuration independently of the current working directory.
load_dotenv(Path(__file__).resolve().parents[2] / "backend" / ".env")

from agents.browser_execution.auth_detection import classify_auth_page

STATE_DIR = Path(os.getenv("MOCK_AUTH_STATE_DIR", str(Path.home() / ".makemytrip-agent" / "auth")))


def site_key(url):
    parsed = urlparse(url)
    if parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1"} or parsed.port != 8000:
        raise ValueError("Authentication only supported for approved local mock site")
    return "mock-localhost-8000"  # localhost and 127.0.0.1 represent one mock site


def state_path(url):
    return STATE_DIR / (site_key(url) + ".json")


def restore_session(context, url):
    path = state_path(url)
    if not path.is_file():
        return False
    try:
        context.add_cookies(json.loads(path.read_text(encoding="utf-8")).get("cookies", []))
        return True
    except (ValueError, OSError):
        return False


def save_session(context, url):
    path = state_path(url)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Playwright storage_state preserves cookies and localStorage.
    context.storage_state(path=str(path))
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def get_credentials(url):
    """Read opt-in local demo credentials from environment, never source code."""
    site_key(url)
    username = os.getenv("MOCK_SITE_USERNAME", "")
    password = os.getenv("MOCK_SITE_PASSWORD", "")
    return (username, password) if username and password else None


def authenticate(browser, target_url):
    """Return PUBLIC, AUTHENTICATED or HUMAN_REQUIRED; no pause/resume here."""
    page = browser.page
    kind = classify_auth_page(page)
    if kind == "PUBLIC":
        return {"ok": True, "status": "PUBLIC"}

    creds = get_credentials(target_url)
    if not creds:
        return {"ok": False, "status": "HUMAN_REQUIRED", "auth_page": kind,
                "reason": "No saved demo credentials; human signup/login required"}

    # Known mock login URL can be configured explicitly. Never guess external URLs.
    login_url = os.getenv("MOCK_SITE_LOGIN_URL", "http://localhost:8000/login.html")
    if site_key(login_url) != site_key(target_url):
        return {"ok": False, "status": "HUMAN_REQUIRED", "auth_page": kind,
                "reason": "Login URL is not in the approved mock site"}
    if kind != "LOGIN":
        result = browser.navigate(login_url)
        if not result["ok"]:
            return {"ok": False, "status": "HUMAN_REQUIRED", "auth_page": kind,
                    "reason": "Configured login page unavailable"}
    if classify_auth_page(page) != "LOGIN":
        return {"ok": False, "status": "HUMAN_REQUIRED", "auth_page": kind,
                "reason": "Login form not recognized"}

    user, password = creds
    try:
        username_field = page.locator('input[type="email"], input[name="username"], input[name="email"]').first
        password_field = page.locator('input[type="password"]').first
        submit = page.locator('button[type="submit"], input[type="submit"]').first
        if not (username_field.count() and password_field.count() and submit.count()):
            raise ValueError("Login fields missing")
        username_field.fill(user)
        password_field.fill(password)
        submit.click(timeout=10000)
        page.locator('[data-auth-status="authenticated"]').wait_for(state="attached", timeout=5000)
        # Verify the explicit success marker before returning to the approved target.
        navigation = browser.navigate(target_url)
        if not navigation["ok"] or classify_auth_page(page) != "PUBLIC":
            raise ValueError("Protected page still requires authentication")
        save_session(page.context, target_url)
        return {"ok": True, "status": "AUTHENTICATED"}
    except Exception:
        return {"ok": False, "status": "HUMAN_REQUIRED", "auth_page": "LOGIN",
                "reason": "Automatic login failed or could not be verified"}
