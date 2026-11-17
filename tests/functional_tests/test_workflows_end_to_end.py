"""Functional tests: each workflow goes baseline (v1) -> comparison (v2) and finds the planted changes."""
from collections import Counter

import pytest

from tests.conftest import page_url

# What the mock site (v1 -> v2) is built to produce. If you edit the mock pages, update these.
EXPECTED = {
    "offers":    {"changed": 2, "removed": 2, "new": 1, "missing_data": 1},
    "hotels":    {"changed": 3, "noise": 1, "unchanged": 1, "missing_data": 1, "new": 1, "removed": 1},
    "campaigns": {"changed": 3, "formatting": 1, "missing_data": 1, "new": 1, "removed": 1},
}


@pytest.mark.parametrize("workflow", EXPECTED)
def test_first_run_saves_a_baseline(engine, workflow):
    out = engine.run_workflow(workflow, page_url("v1", workflow))
    assert out["state"] == "completed"
    assert out["baseline"] is True
    assert out["changes"] == []
    assert len(out["records"]) > 0


@pytest.mark.parametrize("workflow", EXPECTED)
def test_second_run_detects_the_planted_changes(engine, workflow):
    engine.run_workflow(workflow, page_url("v1", workflow))
    out = engine.run_workflow(workflow, page_url("v2", workflow))
    assert out["baseline"] is False
    assert Counter(c["kind"] for c in out["changes"]) == EXPECTED[workflow]
    # a low-confidence item must go to a human, not be silently trusted
    assert out["state"] == "pending_review"
    assert "Needs human confirmation" in out["report"]


@pytest.mark.parametrize("workflow", EXPECTED)
def test_same_page_twice_reports_no_business_change(engine, workflow):
    engine.run_workflow(workflow, page_url("v1", workflow))
    out = engine.run_workflow(workflow, page_url("v1", workflow))
    relevant = [c for c in out["changes"] if c["kind"] in ("new", "removed", "changed", "missing_data")]
    assert relevant == []


def test_noise_and_formatting_are_ignored_not_reported(engine):
    engine.run_workflow("hotels", page_url("v1", "hotels"))
    hotels = engine.run_workflow("hotels", page_url("v2", "hotels"))
    assert "small price move" in hotels["report"]
    engine.run_workflow("campaigns", page_url("v1", "campaigns"))
    campaigns = engine.run_workflow("campaigns", page_url("v2", "campaigns"))
    assert "formatting-only" in campaigns["report"]
