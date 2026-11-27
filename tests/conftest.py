"""Shared test helpers. Tests run OFFLINE: the browser is replaced by a fake that reads the
saved pages in mock_site/, the AI is switched off, and every output folder points at a
temporary directory."""
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def isolated_outputs(tmp_path, monkeypatch):
    """Send snapshots, logs, reports and evidence to a temp folder so tests never touch real data."""
    monkeypatch.setenv("SNAPSHOT_DIR", str(tmp_path / "snapshots"))
    monkeypatch.setenv("LOG_PATH", str(tmp_path / "logs" / "runs.jsonl"))
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path / "reports"))
    monkeypatch.setenv("EVIDENCE_DIR", str(tmp_path / "evidence"))
    monkeypatch.setenv("ALLOWED_DOMAINS", "localhost,127.0.0.1")
    monkeypatch.setenv("RATE_LIMIT_SECONDS", "0")


def _ai_off(*args, **kwargs):
    """Stand-in for the DeepSeek functions: always fails, never touches the network."""
    return {"ok": False, "error_type": "ai_disabled_in_tests",
            "detail": "The AI is switched off in the test suite"}


@pytest.fixture(autouse=True)
def no_live_ai(monkeypatch):
    """Tests must never call the real DeepSeek API (it costs money and gives different
    answers every time). If the AI fails, the engine keeps its own report."""
    backend = str(ROOT / "backend")
    if backend not in sys.path:
        sys.path.insert(0, backend)
    try:
        from services import engine_runner
    except Exception:
        return  # tests that do not use the backend do not need this
    monkeypatch.setattr(engine_runner, "evaluate_reasoning", _ai_off)
    monkeypatch.setattr(engine_runner, "generate_completion_summary", _ai_off)


def fake_fetch(url, run_id):
    """Stand-in for safe_fetch: serve http://localhost:8000/v2/hotels.html from mock_site/v2/hotels.html."""
    page = ROOT / "mock_site" / urlparse(url).path.lstrip("/")
    if not page.exists():
        return {"ok": False, "error_type": "source_unavailable", "detail": "page returned status 404"}
    return {"ok": True, "html": page.read_text(encoding="utf-8")}


@pytest.fixture
def engine(monkeypatch):
    """Use offline mock pages for both the old and AI workflow engines."""
    from agents import run

    from agents.workflows import offers, hotels, campaigns
    from agents.snapshot import load_snapshot
    from extraction.schemas.contract import (
        to_contract_batch,
        to_contract_changes,
    )

    monkeypatch.setattr(run, "safe_fetch", fake_fetch)

    workflows = {
        "offers": offers,
        "hotels": hotels,
        "campaigns": campaigns,
    }

    def offline_ai_workflow(workflow_name, objective, url, run_id):
        response = fake_fetch(url, run_id)

        if not response["ok"]:
            return {
                "state": "failed",
                "error_type": response["error_type"],
                "detail": response["detail"],
            }

        workflow = workflows[workflow_name]
        records = workflow.extract(response["html"], url)

        previous = load_snapshot(workflow_name)
        baseline = previous is None

        changes = (
            [] if baseline
            else workflow.compare(previous, records)
        )

        report = None
        if not baseline:
            report, _ = workflow.summarize(changes)

        return {
            "run_id": run_id,
            "workflow": workflow_name,
            "url": url,
            "state": "completed",
            "baseline": baseline,
            "records": records,
            "previous_records": previous or [],
            "changes": changes,
            "report": report,
            "batch": to_contract_batch(
                run_id, workflow_name, records
            ),
            "change_batch": to_contract_changes(
                run_id, changes
            ),
        }

    # Patch the function where engine_runner actually uses it.
    from services import engine_runner
    monkeypatch.setattr(
        engine_runner,
        "run_ai_workflow",
        offline_ai_workflow,
    )

    return run


def page_url(version, name):
    return f"http://localhost:8000/{version}/{name}.html"