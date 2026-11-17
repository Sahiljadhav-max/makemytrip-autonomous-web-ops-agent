"""The workflow engine.  Usage (from the repo root):

    python -m agents.run <workflow> <url>

One run = one workflow on one URL. It ALWAYS returns a result dict and never crashes.
Pass run_id=<the id the backend gave you> so every log line carries the same ID.
"""
import importlib
import sys
import uuid
from pathlib import Path

from agents import config
from agents.browser_execution.safe_fetch import safe_fetch
from agents.runlog import log
from agents.snapshot import load_snapshot, save_snapshot
from extraction.schemas.contract import to_contract_batch, to_contract_changes

WORKFLOWS_DIR = Path(__file__).resolve().parent / "workflows"


def available_workflows():
    return sorted(p.stem for p in WORKFLOWS_DIR.glob("*.py") if p.name != "__init__.py")


def _payloads(run_id, workflow_name, records, changes):
    """The two request bodies the backend expects (see contracts/extraction_contract.md)."""
    return {"batch": to_contract_batch(run_id, workflow_name, records),
            "change_batch": to_contract_changes(run_id, changes)}


def run_workflow(workflow_name, url, run_id=None):
    """Run one workflow on one URL. Always RETURNS a result dict. Never exits."""
    if workflow_name not in available_workflows():
        return {"run_id": run_id, "workflow": workflow_name, "state": "failed",
                "error_type": "unknown_workflow",
                "detail": f"Available workflows: {', '.join(available_workflows())}"}

    workflow = importlib.import_module(f"agents.workflows.{workflow_name}")
    # The backend creates the official run_id. Only make one up when running standalone.
    run_id = run_id if run_id is not None else uuid.uuid4().hex[:8]
    base = {"run_id": run_id, "workflow": workflow_name, "url": url}
    log(run_id, "created", workflow=workflow_name, url=url)

    def fail(error_type, detail):
        log(run_id, "failed", error_type=error_type, detail=detail)
        return {**base, "state": "failed", "error_type": error_type, "detail": detail}

    try:
        log(run_id, "running")
        page = safe_fetch(url, run_id)
        if not page["ok"]:
            return fail(page["error_type"], page["detail"])

        log(run_id, "extracting")
        records = workflow.extract(page["html"], url)
        if not records:
            return fail("layout_changed", "nothing could be extracted from the page")

        previous = load_snapshot(workflow_name)
        if previous is None:
            save_snapshot(records, workflow_name)
            log(run_id, "completed", note="baseline saved, nothing to compare yet", records=len(records))
            return {**base, "state": "completed", "baseline": True,
                    "records": records, "changes": [], "report": None,
                    **_payloads(run_id, workflow_name, records, [])}

        log(run_id, "comparing", old=len(previous), new=len(records))
        changes = workflow.compare(previous, records)
        report, status = workflow.summarize(changes)

        reports = config.reports_dir()
        reports.mkdir(parents=True, exist_ok=True)
        (reports / f"latest_report_{workflow_name}.txt").write_text(report, encoding="utf-8")

        save_snapshot(records, workflow_name)
        log(run_id, status)
        return {**base, "state": status, "baseline": False,
                "records": records, "changes": changes, "report": report,
                **_payloads(run_id, workflow_name, records, changes)}

    except Exception as e:  # anything unexpected becomes a visible failure, not a crash
        return fail("unexpected_error", str(e))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python -m agents.run <workflow> <url>")
        print("Available workflows:", ", ".join(available_workflows()))
        sys.exit(1)

    out = run_workflow(sys.argv[1], sys.argv[2])
    if out.get("report"):
        print("\n" + out["report"] + "\n")
    sys.exit(1 if out["state"] == "failed" else 0)
