"""Edge cases from section 7.7 of the project document: the system must FAIL VISIBLY, never crash."""
from tests.conftest import page_url


def test_changed_layout_is_reported_not_guessed(engine):
    out = engine.run_workflow("offers", "http://localhost:8000/broken/offers.html")
    assert out["state"] == "failed"
    assert out["error_type"] == "layout_changed"


def test_unavailable_page_is_a_visible_failure(engine):
    out = engine.run_workflow("offers", "http://localhost:8000/v9/offers.html")
    assert out["state"] == "failed"
    assert out["error_type"] == "source_unavailable"


def test_blocked_site_is_a_policy_failure():
    from agents.run import run_workflow          # real safe_fetch, no fake
    out = run_workflow("offers", "https://www.example.com/offers")
    assert out["state"] == "failed"
    assert out["error_type"] == "policy_restriction"


def test_unknown_workflow_lists_the_available_ones():
    from agents.run import run_workflow
    out = run_workflow("nonsense", "http://localhost:8000/v1/offers.html")
    assert out["error_type"] == "unknown_workflow"
    assert "offers" in out["detail"]


def test_backend_run_id_is_used_everywhere(engine, tmp_path):
    import json
    out = engine.run_workflow("hotels", page_url("v1", "hotels"), run_id=42)
    assert out["run_id"] == 42
    lines = [json.loads(l) for l in (tmp_path / "logs" / "runs.jsonl").read_text().splitlines()]
    assert {l["run_id"] for l in lines} == {42}


def test_run_id_is_generated_only_when_none_is_given(engine):
    out = engine.run_workflow("hotels", page_url("v1", "hotels"))
    assert isinstance(out["run_id"], str) and len(out["run_id"]) == 8

def test_damaged_snapshot_is_treated_as_a_first_run(engine, tmp_path):
    snap = tmp_path / "snapshots"
    snap.mkdir()
    (snap / "offers_latest.json").write_text("")
    out = engine.run_workflow("offers", page_url("v1", "offers"))
    assert out["state"] == "completed"
    assert out["baseline"] is True
