"""Settings for the engine, read from environment variables (and the repo's .env file).

Why this file exists: the allowed domains, the polite delay and the output folders are
SAFETY CONTROLS. They live in configuration, not hardcoded in the code, so a reviewer
can see they are adjustable. Values are read when called (not at import), so tests can
point them at temporary folders.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the repo root


def _load_env_file():
    """Read KEY=VALUE lines from <repo>/.env into os.environ (never overrides real env vars)."""
    env_file = ROOT / "backend" / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()


def allowed_domains():
    """Hosts the browser may visit. Anything else is refused (policy_restriction)."""
    raw = os.getenv("ALLOWED_DOMAINS", "localhost,127.0.0.1")
    return {d.strip().lower() for d in raw.split(",") if d.strip()}


def rate_limit_seconds():
    """Seconds to wait before each page visit, so we never hammer a site."""
    try:
        return float(os.getenv("RATE_LIMIT_SECONDS", "1"))
    except ValueError:
        return 1.0


def _dir(env_name, default_name):
    return Path(os.getenv(env_name, ROOT / default_name))


def evidence_dir():   # screenshots + saved HTML of every page we visited
    return _dir("EVIDENCE_DIR", "evidence")


def log_path():       # one JSON line per run event (the audit trail)
    return Path(os.getenv("LOG_PATH", ROOT / "logs" / "runs.jsonl"))


def snapshot_dir():   # the "previous run" records used for comparison
    return _dir("SNAPSHOT_DIR", "data/snapshots")


def reports_dir():    # latest text report per workflow
    return _dir("REPORTS_DIR", "reports")
