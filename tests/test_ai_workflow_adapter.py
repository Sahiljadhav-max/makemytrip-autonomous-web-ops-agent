
from agents.browser_execution.ai_workflow_adapter import run_ai_workflow


def test_ai_workflow_adapter_baseline():
    records = [
        {
            "name": "Test Offer",
            "discount_text": "10% off",
            "discount_type": "percentage",
            "discount_value": 10,
            "valid_till": "2026-12-31",
            "source_url": "http://localhost:8000/v1/offers.html",
            "confidence": 0.95,
        }
    ]

    def fake_extraction(**kwargs):
        return {
            "ok": True,
            "status": "completed",
            "records": records,
            "final_url": kwargs["url"],
            "history": [],
        }

    result = run_ai_workflow(
        workflow_name="offers",
        objective="Collect travel offers",
        url="http://localhost:8000/v1/offers.html",
        run_id=123,
        extraction_function=fake_extraction,
        snapshot_loader=lambda workflow: None,
    )

    assert result["state"] == "completed"
    assert result["baseline"] is True
    assert result["records"] == records
    assert result["previous_records"] == []
    assert result["changes"] == []
    assert result["run_id"] == 123
    assert "batch" in result
    assert "change_batch" in result


def test_ai_workflow_adapter_failure():
    def fake_extraction(**kwargs):
        return {
            "ok": False,
            "status": "navigation_failed",
            "error": "Page unavailable",
        }

    result = run_ai_workflow(
        workflow_name="offers",
        objective="Collect offers",
        url="http://localhost:8000/v1/offers.html",
        run_id=124,
        extraction_function=fake_extraction,
    )

    assert result["state"] == "failed"
    assert result["error_type"] == "navigation_failed"


def test_ai_workflow_adapter_human_required():
    def fake_extraction(**kwargs):
        return {
            "ok": True,
            "status": "human_required",
            "history": [],
        }

    result = run_ai_workflow(
        workflow_name="offers",
        objective="Collect offers",
        url="http://localhost:8000/v1/offers.html",
        run_id=125,
        extraction_function=fake_extraction,
    )

    assert result["state"] == "human_required"
    assert result["error_type"] == "human_required"

def test_ai_workflow_adapter_comparison():
    url = "http://localhost:8000/v1/offers.html"

    previous_records = [
        {
            "name": "Test Offer",
            "discount_text": "10% off",
            "discount_type": "percentage",
            "discount_value": 10,
            "valid_till": "2026-12-31",
            "source_url": url,
            "confidence": 0.95,
        }
    ]

    current_records = [
        {
            **previous_records[0],
            "discount_text": "20% off",
            "discount_value": 20,
        }
    ]

    def fake_extraction(**kwargs):
        return {
            "ok": True,
            "status": "completed",
            "records": current_records,
            "final_url": kwargs["url"],
            "history": [],
        }

    result = run_ai_workflow(
        workflow_name="offers",
        objective="Monitor travel discounts",
        url=url,
        run_id=126,
        extraction_function=fake_extraction,
        snapshot_loader=lambda workflow: previous_records,
    )

    assert result["state"] == "completed"
    assert result["baseline"] is False
    assert result["previous_records"] == previous_records
    assert result["records"] == current_records
    assert len(result["changes"]) > 0
    assert result["report"] is not None

    # The adapter must not modify the previous snapshot.
    assert previous_records[0]["discount_value"] == 10
    assert current_records[0]["discount_value"] == 20


def test_ai_workflow_adapter_does_not_save_snapshot(
    monkeypatch, tmp_path
):
    import json
    from agents import config

    monkeypatch.setattr(
        config,
        "snapshot_dir",
        lambda: tmp_path,
    )

    url = "http://localhost:8000/v1/offers.html"

    previous_records = [{
        "name": "Test Offer",
        "discount_text": "10% off",
        "discount_type": "percentage",
        "discount_value": 10,
        "valid_till": "2026-12-31",
        "source_url": url,
        "confidence": 0.95,
    }]

    snapshot_file = tmp_path / "offers_latest.json"
    snapshot_file.write_text(
        json.dumps(previous_records),
        encoding="utf-8",
    )

    current_records = [{
        **previous_records[0],
        "discount_text": "20% off",
        "discount_value": 20,
    }]

    def fake_extraction(**kwargs):
        return {
            "ok": True,
            "status": "completed",
            "records": current_records,
            "final_url": kwargs["url"],
            "history": [],
        }

    result = run_ai_workflow(
        workflow_name="offers",
        objective="Monitor offers",
        url=url,
        run_id=127,
        extraction_function=fake_extraction,
    )

    assert result["state"] == "completed"
    assert result["baseline"] is False

    saved_records = json.loads(
        snapshot_file.read_text(encoding="utf-8")
    )

    assert saved_records == previous_records


def test_ai_workflow_adapter_comparison_error(monkeypatch):
    from agents.browser_execution import ai_workflow_adapter

    url = "http://localhost:8000/v1/offers.html"

    records = [{
        "name": "Test Offer",
        "discount_text": "10% off",
        "discount_type": "percentage",
        "discount_value": 10,
        "valid_till": "2026-12-31",
        "source_url": url,
        "confidence": 0.95,
    }]

    def fake_extraction(**kwargs):
        return {
            "ok": True,
            "status": "completed",
            "records": records,
            "final_url": kwargs["url"],
            "history": [],
        }

    def broken_compare(previous, current):
        raise ValueError("Comparison failed")

    monkeypatch.setattr(
        ai_workflow_adapter.WORKFLOWS["offers"],
        "compare",
        broken_compare,
    )

    result = run_ai_workflow(
        workflow_name="offers",
        objective="Monitor offers",
        url=url,
        run_id=128,
        extraction_function=fake_extraction,
        snapshot_loader=lambda workflow: records,
    )

    assert result["state"] == "failed"
    assert result["error_type"] == "comparison_failed"


def test_ai_workflow_adapter_invalid_final_url():
    def fake_extraction(**kwargs):
        return {
            "ok": True,
            "status": "completed",
            "records": [{"name": "Test Offer"}],
            "final_url": None,
            "history": [],
        }

    result = run_ai_workflow(
        workflow_name="offers",
        objective="Monitor travel offers",
        url="http://localhost:8000/v1/offers.html",
        run_id=129,
        extraction_function=fake_extraction,
    )

    assert result["state"] == "failed"
    assert result["error_type"] == "invalid_final_url"
