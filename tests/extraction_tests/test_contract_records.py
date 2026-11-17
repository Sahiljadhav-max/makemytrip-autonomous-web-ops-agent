"""Contract tests: every record the engine produces must match contracts/extraction_contract.md."""
import json
import pathlib

import pytest

from extraction.schemas.contract import to_contract_batch, to_contract_changes
from extraction.validators.contract_check import check_batch, check_record
from tests.conftest import ROOT, page_url

WORKFLOWS = ["offers", "hotels", "campaigns"]


def _batch(workflow, version, run_id=7):
    import importlib
    wf = importlib.import_module(f"agents.workflows.{workflow}")
    html = (ROOT / "mock_site" / version / f"{workflow}.html").read_text(encoding="utf-8")
    return to_contract_batch(run_id, workflow, wf.extract(html, page_url(version, workflow)))


@pytest.mark.parametrize("version", ["v1", "v2"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_every_record_matches_the_contract(workflow, version):
    batch = _batch(workflow, version)
    assert len(batch["records"]) > 0
    assert check_batch(batch) == {}


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_batch_can_be_sent_as_json(workflow):
    batch = _batch(workflow, "v2")
    assert json.loads(json.dumps(batch)) == batch
    assert batch["run_id"] == 7 and batch["workflow"] == workflow


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_every_record_keeps_its_evidence_snippet(workflow):
    for rec in _batch(workflow, "v1")["records"]:
        assert rec["snippet"].strip() != ""


def test_low_confidence_records_are_flagged_for_review():
    for workflow in WORKFLOWS:
        for rec in _batch(workflow, "v1")["records"]:
            assert rec["needs_review"] == (rec["confidence"] < 0.7)
    flagged = [r for r in _batch("hotels", "v1")["records"] if r["needs_review"]]
    assert flagged and flagged[0]["numeric_value"] is None
    assert "price not stated as a number" in flagged[0]["validation_notes"]


def test_a_06_confidence_record_is_flagged():
    """Sandhya's old 0.6 cut-off would have missed these; the contract's 0.7 catches them."""
    campaigns = _batch("campaigns", "v1")["records"]
    sixty = [r for r in campaigns if r["confidence"] == 0.6]
    assert sixty and all(r["needs_review"] for r in sixty)


def test_hotel_record_fields():
    rec = next(r for r in _batch("hotels", "v1")["records"] if r["entity"] == "Seaside Resort Goa (Deluxe Room)")
    assert rec["value_type"] == "price" and rec["numeric_value"] == 6500.0 and rec["currency"] == "INR"
    assert rec["observed_value"] == "Rs 6,500 per night"
    assert rec["data"] == {"city": "Goa", "room": "Deluxe Room", "availability": "available"}


def test_offer_record_fields():
    rec = next(r for r in _batch("offers", "v1")["records"] if r["entity"] == "Goa Year-End Escape")
    assert rec["value_type"] == "percent" and rec["numeric_value"] == 15.0 and rec["currency"] is None
    assert rec["data"] == {"valid_till": "2026-12-31"}


def test_campaign_record_fields():
    rec = next(r for r in _batch("campaigns", "v1")["records"] if r["data"]["slug"] == "diwali-dhamaka")
    assert rec["entity"] == "Diwali Dhamaka: Fly Happy, Pay Less"
    assert rec["value_type"] == "percent" and rec["numeric_value"] == 30.0
    assert set(rec["data"]) == {"slug", "headline", "cta", "placement", "valid_till"}


def test_engine_result_carries_both_request_bodies(engine):
    engine.run_workflow("hotels", page_url("v1", "hotels"))
    out = engine.run_workflow("hotels", page_url("v2", "hotels"), run_id=9)
    assert out["batch"]["run_id"] == 9 and out["change_batch"]["run_id"] == 9
    assert check_batch(out["batch"]) == {}
    for change in out["change_batch"]["changes"]:
        assert set(change) == {"entity", "kind", "detail", "confidence"}
    assert len(out["change_batch"]["changes"]) == len(out["changes"])


def test_baseline_run_sends_records_and_no_changes(engine):
    out = engine.run_workflow("offers", page_url("v1", "offers"), run_id=3)
    assert len(out["batch"]["records"]) == 5 and out["change_batch"]["changes"] == []


def test_the_validator_catches_bad_records():
    good = _batch("hotels", "v1")["records"][0]
    assert check_record(good) == []
    assert any("confidence" in p for p in check_record({**good, "confidence": 1.5}))
    assert any("needs_review" in p for p in check_record({**good, "needs_review": True}))
    assert any("value_type" in p for p in check_record({**good, "value_type": "banana"}))
    assert any("snippet" in p for p in check_record({k: v for k, v in good.items() if k != "snippet"}))
    assert any("validation_notes" in p for p in check_record({**good, "validation_notes": "oops"}))
    assert any("observed_at" in p for p in check_record({**good, "observed_at": "yesterday"}))
    assert check_batch({"records": []}) != {}


def test_change_conversion_uses_entity_not_name():
    out = to_contract_changes(5, [{"name": "X", "kind": "new", "detail": "d", "confidence": 0.95}])
    assert out == {"run_id": 5, "changes": [{"entity": "X", "kind": "new", "detail": "d", "confidence": 0.95}]}
