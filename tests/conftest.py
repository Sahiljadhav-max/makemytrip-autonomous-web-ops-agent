"""Shared test helpers. Tests run OFFLINE: the browser is replaced by a fake that reads the
saved pages in mock_site/, and every output folder points at a temporary directory."""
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


def fake_fetch(url, run_id):
    """Stand-in for safe_fetch: serve http://localhost:8000/v2/hotels.html from mock_site/v2/hotels.html."""
    page = ROOT / "mock_site" / urlparse(url).path.lstrip("/")
    if not page.exists():
        return {"ok": False, "error_type": "source_unavailable", "detail": "page returned status 404"}
    return {"ok": True, "html": page.read_text(encoding="utf-8")}


@pytest.fixture
def engine(monkeypatch):
    """The engine module with the browser swapped for fake_fetch."""
    from agents import run
    monkeypatch.setattr(run, "safe_fetch", fake_fetch)
    return run


def page_url(version, name):
    return f"http://localhost:8000/{version}/{name}.html"
