import requests

from app.config import API_BASE_URL, REQUEST_TIMEOUT

class APIError(Exception):
    """Raised when the backend request fails."""
    pass


def request_api(method, endpoint, payload=None):
    """Send an HTTP request to the FastAPI backend."""

    url = f"{API_BASE_URL}{endpoint}"

    try:
        response = requests.request(
            method=method,
            url=url,
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()

        if not response.content:
            return {}

        content_type = response.headers.get("content-type", "")

        if "application/json" in content_type:
            return response.json()

        return response.text

    except requests.exceptions.Timeout:
        raise APIError("Backend request timed out. Please try again.")

    except requests.exceptions.ConnectionError:
        raise APIError(
            f"Cannot connect to backend at {API_BASE_URL}. "
            "Make sure your FastAPI server is running."
        )

    except requests.exceptions.HTTPError as error:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text

        raise APIError(f"Backend error ({response.status_code}): {detail}")

    except requests.exceptions.RequestException as error:
        raise APIError(f"Request failed: {error}")


# -------------------------
# Backend health
# -------------------------

def check_backend():
    return request_api("GET", "/health")


# -------------------------
# Tasks
# -------------------------

def create_task(payload):
    return request_api("POST", "/api/tasks", payload)

def create_ai_plan(task_id, website_url):
    return request_api(
        "POST",
        "/api/ai/plan",
        {
            "task_id": task_id,
            "url_hint": website_url,
        },
    )


def get_tasks():
    return request_api("GET", "/api/tasks")


# -------------------------
# Plans
# -------------------------

def create_plan(payload):
    return request_api("POST", "/api/plans", payload)


def get_plan(plan_id):
    return request_api("GET", f"/api/plans/{plan_id}")


def approve_plan(plan_id):
    return request_api(
        "POST",
        f"/api/plans/{plan_id}/approve"
    )


# -------------------------
# Runs
# -------------------------

def start_run(payload):
    return request_api("POST", "/api/runs", payload)


def get_run(run_id):
    return request_api("GET", f"/api/runs/{run_id}")
def execute_run(run_id):
    return request_api(
        "POST",
        f"/api/runs/{run_id}/execute"
    )


# -------------------------
# Proposed endpoints
# These are not yet confirmed as implemented.
# -------------------------

def get_run_result(run_id):
    return request_api("GET", f"/api/runs/{run_id}/result")


def submit_feedback(payload):
    return request_api("POST", "/api/feedback", payload)


def get_run_evidence(run_id):
    return request_api("GET", f"/api/runs/{run_id}/evidence")


def get_dashboard_stats():
    return request_api("GET", "/api/stats")

def get_ai_run_result(run_id):
    return request_api("GET", f"/api/runs/{run_id}/ai")



def resume_auth(run_id):
    return request_api("POST", f"/api/runs/{run_id}/resume-auth")
