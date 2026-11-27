"""Risk-based human review: each flagged finding has its own review status, and a run is only
completed when no flagged finding is still pending.

Same setup as test_backend_connection.py: offline browser, throw-away SQLite database."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Must happen BEFORE the backend is imported: point it at a throw-away database
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()) / 'test_review.db'}"
sys.path.insert(0, str(ROOT / "backend"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from tests.conftest import page_url  # noqa: E402

# Two flagged findings (missing data, low confidence) and one normal finding
MISSING = {"entity": "Ooty hotel", "kind": "missing_data", "detail": "price not found", "confidence": 0.9}
LOW = {"entity": "Goa hotel", "kind": "changed", "detail": "price changed", "confidence": 0.5}
FINE = {"entity": "Pune hotel", "kind": "changed", "detail": "price changed", "confidence": 0.95}


@pytest.fixture
def client(engine):  # `engine` swaps the browser for the offline fake
    from main import app
    return TestClient(app)


def start_run(client, workflow, url):
    task = client.post("/api/tasks", json={"name": f"{workflow} test", "objective": "monitor",
                                           "target_domains": ["localhost"]}).json()
    steps = [{"action": "open_page", "workflow": workflow, "url": url}]
    plan = client.post("/api/plans", json={"task_id": task["id"], "steps": steps}).json()
    run = client.post("/api/runs", json={"plan_id": plan["id"]}).json()

    return run["id"]


def run_state(client, run_id):
    return client.get(f"/api/runs/{run_id}").json()["state"]


def pending_review_run(client):
    """A run waiting for review (the AI is switched off in tests, so it always waits)."""
    start_run(client, "offers", page_url("v1", "offers"))
    run_id = start_run(client, "offers", page_url("v2", "offers"))
    assert run_state(client, run_id) == "pending_review"
    return run_id


def save_changes(client, run_id, changes):
    """Replaces the run's findings with exactly these ones."""
    response = client.post("/api/compare", json={"run_id": run_id, "changes": changes})
    assert response.status_code == 201
    return {c["entity"]: c for c in response.json()["changes"]}


def give_feedback(client, run_id, decision, comparison_id=None):
    response = client.post("/api/feedback", json={
        "run_id": run_id, "comparison_id": comparison_id,
        "reviewer": "tester", "decision": decision})
    assert response.status_code == 201


def finding_status(comparison_id):
    from database.db import SessionLocal
    from database.models import Comparison
    db = SessionLocal()
    try:
        return db.get(Comparison, comparison_id).review_status
    finally:
        db.close()


def count_pending(run_id):
    from database.db import SessionLocal
    from database.models import Comparison
    db = SessionLocal()
    try:
        return db.query(Comparison).filter(
            Comparison.run_id == run_id, Comparison.review_status == "pending").count()
    finally:
        db.close()


def recorded_decisions(run_id):
    from database.db import SessionLocal
    from database.models import Feedback
    db = SessionLocal()
    try:
        rows = db.query(Feedback).filter(Feedback.run_id == run_id).order_by(Feedback.id).all()
        return [(r.comparison_id, r.decision) for r in rows]
    finally:
        db.close()


def test_flagged_findings_start_pending_and_normal_ones_do_not_need_review(client):
    run_id = pending_review_run(client)
    found = save_changes(client, run_id, [MISSING, LOW, FINE])
    assert found["Ooty hotel"]["review_status"] == "pending"
    assert found["Goa hotel"]["review_status"] == "pending"
    assert found["Pune hotel"]["review_status"] == "not_required"
    assert found["Ooty hotel"]["review_required"] is True
    assert found["Pune hotel"]["review_required"] is False


def test_one_decision_updates_only_that_finding_and_the_run_waits_for_the_rest(client):
    run_id = pending_review_run(client)
    found = save_changes(client, run_id, [MISSING, LOW, FINE])

    give_feedback(client, run_id, "rejected", found["Ooty hotel"]["id"])
    assert finding_status(found["Ooty hotel"]["id"]) == "rejected"
    assert finding_status(found["Goa hotel"]["id"]) == "pending"   # untouched
    assert run_state(client, run_id) == "pending_review"           # still waiting

    give_feedback(client, run_id, "corrected", found["Goa hotel"]["id"])
    assert finding_status(found["Goa hotel"]["id"]) == "corrected"
    assert run_state(client, run_id) == "completed"                # nothing pending any more


def test_every_reviewer_decision_is_recorded(client):
    run_id = pending_review_run(client)
    found = save_changes(client, run_id, [MISSING, LOW])
    give_feedback(client, run_id, "accepted", found["Ooty hotel"]["id"])
    give_feedback(client, run_id, "corrected", found["Goa hotel"]["id"])
    assert recorded_decisions(run_id) == [
        (found["Ooty hotel"]["id"], "accepted"),
        (found["Goa hotel"]["id"], "corrected"),
    ]


def test_a_decision_on_a_normal_finding_does_not_resolve_the_run(client):
    run_id = pending_review_run(client)
    found = save_changes(client, run_id, [MISSING, FINE])
    give_feedback(client, run_id, "accepted", found["Pune hotel"]["id"])
    assert finding_status(found["Pune hotel"]["id"]) == "not_required"  # unchanged
    assert finding_status(found["Ooty hotel"]["id"]) == "pending"
    assert run_state(client, run_id) == "pending_review"


def test_run_level_feedback_does_not_complete_a_run_with_pending_findings(client):
    run_id = pending_review_run(client)
    save_changes(client, run_id, [MISSING, LOW])
    give_feedback(client, run_id, "accepted")  # no comparison_id
    assert count_pending(run_id) == 2
    assert run_state(client, run_id) == "pending_review"


def test_run_level_feedback_completes_a_run_with_nothing_pending(client):
    run_id = pending_review_run(client)
    save_changes(client, run_id, [FINE])
    give_feedback(client, run_id, "accepted")  # no comparison_id
    assert run_state(client, run_id) == "completed"


def test_ai_saying_completed_cannot_override_an_unresolved_review(client, monkeypatch):
    from services import engine_runner

    def ai_reasoning(*args, **kwargs):
        return {"ok": True, "reasoning": {"summary": "fake reasoning"}}

    def ai_completion(*args, **kwargs):
        return {"ok": True, "completion": {"status": "completed"},
                "report_text": "Fake AI report", "status": "completed"}

    monkeypatch.setattr(engine_runner, "evaluate_reasoning", ai_reasoning)
    monkeypatch.setattr(engine_runner, "generate_completion_summary", ai_completion)

    start_run(client, "offers", page_url("v1", "offers"))
    run_id = start_run(client, "offers", page_url("v2", "offers"))

    assert count_pending(run_id) > 0                       # the engine flagged something
    assert run_state(client, run_id) == "pending_review"   # the AI's "completed" was ignored


def test_findings_with_feedback_cannot_be_replaced(client):
    run_id = pending_review_run(client)
    found = save_changes(client, run_id, [MISSING, LOW])
    reviewed = found["Ooty hotel"]["id"]
    give_feedback(client, run_id, "accepted", reviewed)

    response = client.post("/api/compare", json={"run_id": run_id, "changes": [FINE]})

    assert response.status_code == 409
    assert finding_status(reviewed) == "accepted"                    # nothing was deleted
    assert finding_status(found["Goa hotel"]["id"]) == "pending"
    assert recorded_decisions(run_id) == [(reviewed, "accepted")]


def test_run_level_feedback_does_not_block_replacing_findings(client):
    run_id = pending_review_run(client)
    save_changes(client, run_id, [MISSING])
    give_feedback(client, run_id, "accepted")  # no comparison_id, so it points to no finding

    found = save_changes(client, run_id, [LOW])  # asserts 201

    assert found["Goa hotel"]["review_status"] == "pending"
    assert recorded_decisions(run_id) == [(None, "accepted")]


def test_ai_asking_for_review_with_nothing_flagged_waits_for_one_decision(client, monkeypatch):
    from api import compare
    from services import engine_runner

    def ai_reasoning(*args, **kwargs):
        return {"ok": True, "reasoning": {"summary": "fake reasoning"}}

    def ai_completion(*args, **kwargs):
        return {"ok": True, "completion": {"status": "pending_review"},
                "report_text": "Fake AI report", "status": "pending_review"}

    monkeypatch.setattr(compare, "needs_human_review", lambda kind, confidence: False)
    monkeypatch.setattr(engine_runner, "evaluate_reasoning", ai_reasoning)
    monkeypatch.setattr(engine_runner, "generate_completion_summary", ai_completion)

    start_run(client, "offers", page_url("v1", "offers"))
    run_id = start_run(client, "offers", page_url("v2", "offers"))

    assert count_pending(run_id) == 0                      # nothing is flagged
    assert run_state(client, run_id) == "pending_review"   # the AI's request is respected

    give_feedback(client, run_id, "accepted")
    assert run_state(client, run_id) == "completed"


def test_state_endpoint_cannot_complete_a_run_until_every_review_is_resolved(client):
    run_id = pending_review_run(client)
    found = save_changes(client, run_id, [MISSING, LOW])

    def try_to_complete():
        return client.post(f"/api/runs/{run_id}/state", json={"state": "completed"})

    assert try_to_complete().status_code == 409            # two reviews pending
    assert run_state(client, run_id) == "pending_review"

    give_feedback(client, run_id, "accepted", found["Ooty hotel"]["id"])
    assert try_to_complete().status_code == 409            # one review still pending
    assert run_state(client, run_id) == "pending_review"

    give_feedback(client, run_id, "rejected", found["Goa hotel"]["id"])
    assert run_state(client, run_id) == "completed"        # the last decision completes it


def task_status(task_id):
    from database.db import SessionLocal
    from database.models import Task
    db = SessionLocal()
    try:
        return db.get(Task, task_id).status
    finally:
        db.close()


def task_id_of(client, run_id):
    return client.get(f"/api/runs/{run_id}").json()["task_id"]


def ai_asks_for_review_with_nothing_flagged(client, monkeypatch):
    """A run that the AI sent to review although no finding is flagged."""
    from api import compare
    from services import engine_runner

    def ai_reasoning(*args, **kwargs):
        return {"ok": True, "reasoning": {"summary": "fake reasoning"}}

    def ai_completion(*args, **kwargs):
        return {"ok": True, "completion": {"status": "pending_review"},
                "report_text": "Fake AI report", "status": "pending_review"}

    monkeypatch.setattr(compare, "needs_human_review", lambda kind, confidence: False)
    monkeypatch.setattr(engine_runner, "evaluate_reasoning", ai_reasoning)
    monkeypatch.setattr(engine_runner, "generate_completion_summary", ai_completion)

    start_run(client, "offers", page_url("v1", "offers"))
    run_id = start_run(client, "offers", page_url("v2", "offers"))
    assert count_pending(run_id) == 0
    assert run_state(client, run_id) == "pending_review"
    return run_id


def test_feedback_that_completes_a_run_also_completes_the_task(client):
    run_id = pending_review_run(client)
    task_id = task_id_of(client, run_id)
    found = save_changes(client, run_id, [MISSING, LOW])
    assert task_status(task_id) == "pending_review"

    give_feedback(client, run_id, "accepted", found["Ooty hotel"]["id"])
    assert run_state(client, run_id) == "pending_review"
    assert task_status(task_id) == "pending_review"       # one finding is still pending

    give_feedback(client, run_id, "rejected", found["Goa hotel"]["id"])
    assert run_state(client, run_id) == "completed"
    assert task_status(task_id) == "completed"            # the task follows the run


def test_feedback_on_an_unrelated_finding_cannot_complete_a_run_that_waits_for_review(client, monkeypatch):
    run_id = ai_asks_for_review_with_nothing_flagged(client, monkeypatch)
    task_id = task_id_of(client, run_id)
    found = save_changes(client, run_id, [FINE])           # a normal finding, not flagged

    give_feedback(client, run_id, "accepted", found["Pune hotel"]["id"])

    assert recorded_decisions(run_id) == [(found["Pune hotel"]["id"], "accepted")]  # still saved
    assert finding_status(found["Pune hotel"]["id"]) == "not_required"
    assert run_state(client, run_id) == "pending_review"   # NOT completed
    assert task_status(task_id) == "pending_review"

    give_feedback(client, run_id, "accepted")              # a real decision for the run
    assert run_state(client, run_id) == "completed"
    assert task_status(task_id) == "completed"


def test_feedback_for_a_finding_of_another_run_cannot_complete_this_run(client, monkeypatch):
    run_a = ai_asks_for_review_with_nothing_flagged(client, monkeypatch)
    run_b = start_run(client, "offers", page_url("v2", "offers"))
    other = save_changes(client, run_b, [MISSING])          # a finding that belongs to run B

    response = client.post("/api/feedback", json={
        "run_id": run_a, "comparison_id": other["Ooty hotel"]["id"],
        "reviewer": "tester", "decision": "accepted"})

    assert response.status_code == 404
    assert recorded_decisions(run_a) == []
    assert run_state(client, run_a) == "pending_review"


def test_state_endpoint_cannot_complete_a_run_that_has_no_review_decision(client, monkeypatch):
    run_id = ai_asks_for_review_with_nothing_flagged(client, monkeypatch)
    task_id = task_id_of(client, run_id)
    found = save_changes(client, run_id, [FINE])

    def try_to_complete():
        return client.post(f"/api/runs/{run_id}/state", json={"state": "completed"})

    assert try_to_complete().status_code == 409            # no decision at all
    assert run_state(client, run_id) == "pending_review"

    give_feedback(client, run_id, "accepted", found["Pune hotel"]["id"])
    assert try_to_complete().status_code == 409            # a decision on a normal finding does not count
    assert run_state(client, run_id) == "pending_review"
    assert task_status(task_id) == "pending_review"

    give_feedback(client, run_id, "accepted")              # now there is a real decision
    assert run_state(client, run_id) == "completed"