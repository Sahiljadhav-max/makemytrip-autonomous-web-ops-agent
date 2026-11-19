"""The backend runs the engine and stores its output.

The browser is replaced by the offline fake from conftest.py, and the database is a temporary
SQLite file, so this runs anywhere with no server and no Supabase."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Must happen BEFORE the backend is imported: point it at a throw-away database
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()) / 'test.db'}"
sys.path.insert(0, str(ROOT / "backend"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from tests.conftest import page_url  # noqa: E402


@pytest.fixture
def client(engine):  # `engine` swaps the browser for the offline fake
    from main import app
    return TestClient(app)


def start_run(client, workflow, url, steps=None):
    task = client.post("/api/tasks", json={"name": f"{workflow} test", "objective": "monitor",
                                           "target_domains": ["localhost"]}).json()
    steps = steps if steps is not None else [{"action": "open_page", "workflow": workflow, "url": url}]
    plan = client.post("/api/plans", json={"task_id": task["id"], "steps": steps}).json()
    run = client.post("/api/runs", json={"plan_id": plan["id"]}).json()
    # The TestClient waits for the background work to finish before it returns
    response = client.post(f"/api/runs/{run['id']}/execute")
    assert response.status_code == 202
    return run["id"]


def kinds(result):
    found = {}
    for change in result["changes"]:
        found[change["kind"]] = found.get(change["kind"], 0) + 1
    return found


def test_first_run_saves_a_baseline_and_second_run_finds_changes(client):
    first = start_run(client, "offers", page_url("v1", "offers"))
    result = client.get(f"/api/runs/{first}/result").json()
    assert result["run"]["state"] == "completed"
    assert result["baseline"] is True
    assert len(result["records"]) == 5 and result["changes"] == []

    second = start_run(client, "offers", page_url("v2", "offers"))
    result = client.get(f"/api/runs/{second}/result").json()
    assert result["run"]["state"] == "pending_review"      # Ooty needs a human
    assert result["baseline"] is False
    assert kinds(result) == {"new": 1, "changed": 2, "removed": 2, "missing_data": 1}
    assert result["report"].startswith("Competitor offer report")
    assert result["run"]["summary"] == result["report"]


def test_every_state_is_logged_in_order(client):
    run_id = start_run(client, "hotels", page_url("v1", "hotels"))
    states = [s["state"] for s in client.get(f"/api/runs/{run_id}").json()["step_log"]]
    assert states[0] == "running" and "extracting" in states and states[-1] == "completed"


def test_records_use_the_contract_shape(client):
    run_id = start_run(client, "hotels", page_url("v1", "hotels"))
    record = client.get(f"/api/runs/{run_id}/result").json()["records"][0]
    for field in ("entity", "observed_value", "value_type", "numeric_value", "currency",
                  "snippet", "source_url", "confidence", "needs_review", "validation_notes",
                  "observed_at", "data"):
        assert field in record


def test_reviewer_can_give_feedback_on_a_change(client):
    start_run(client, "campaigns", page_url("v1", "campaigns"))
    run_id = start_run(client, "campaigns", page_url("v2", "campaigns"))
    change = client.get(f"/api/runs/{run_id}/result").json()["changes"][0]
    response = client.post("/api/feedback", json={"run_id": run_id, "comparison_id": change["id"],
                                                  "reviewer": "tester", "decision": "accepted"})
    assert response.status_code == 201


def test_a_page_that_does_not_exist_fails_with_a_reason(client):
    run_id = start_run(client, "offers", page_url("v9", "offers"))
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["state"] == "failed"
    assert run["failure_reason"].startswith("source_unavailable")


def test_a_plan_without_a_target_fails_with_a_reason(client):
    run_id = start_run(client, "offers", "", steps=[{"action": "just a note"}])
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["state"] == "failed" and "workflow" in run["failure_reason"]


def test_the_same_run_cannot_be_executed_twice(client):
    run_id = start_run(client, "offers", page_url("v1", "offers"))
    assert client.post(f"/api/runs/{run_id}/execute").status_code in (400, 409)
