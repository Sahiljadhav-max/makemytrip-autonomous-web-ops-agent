import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.runs import add_log
from database.db import get_db
from database.models import Comparison, ExtractedRecord, Run, RunLog

router = APIRouter(prefix="/api/compare", tags=["compare"])


class CompareRequest(BaseModel):
    run_id: int
    baseline_run_id: int | None = None


class ComparisonOut(BaseModel):
    id: int
    run_id: int
    entity: str
    change_type: str
    change_class: str
    detail: str
    confidence: float
    created_at: datetime


class CompareOut(BaseModel):
    run_id: int
    baseline_run_id: int | None
    total: int
    new: int
    removed: int
    changed: int
    comparisons: list[ComparisonOut]


def records_by_entity(db: Session, run_id: int) -> dict:
    rows = (
        db.query(ExtractedRecord)
        .filter(ExtractedRecord.run_id == run_id)
        .order_by(ExtractedRecord.id)
        .all()
    )
    # If an entity appears twice, the latest record wins
    return {r.entity: r for r in rows}


def norm(value) -> str:
    return " ".join(str(value).lower().split())


def classify(old: dict, new: dict):
    """Returns (change_class, detail) or None if nothing changed."""
    if old == new:
        return None
    missing = [k for k in old if k not in new]
    if missing:
        return "missing_data", "Missing now: " + ", ".join(missing)
    changed_keys = [k for k in new if norm(old.get(k, "")) != norm(new.get(k, ""))]
    if not changed_keys:
        return "formatting", "Only spacing or letter case changed"
    if "numeric_value" in changed_keys:
        currency = new.get("currency", "")
        return "price_change", f"{old.get('numeric_value')} to {new.get('numeric_value')} {currency}".strip()
    if "observed_value" in changed_keys or "snippet" in changed_keys:
        return "offer_change", "Changed: " + ", ".join(changed_keys)
    return "other_change", "Changed: " + ", ".join(changed_keys)


@router.post("", response_model=CompareOut, status_code=201)
def compare_run(payload: CompareRequest, db: Session = Depends(get_db)):
    run = db.get(Run, payload.run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.state != "comparing":
        raise HTTPException(status_code=400, detail=f"Run must be in 'comparing' state, it is '{run.state}'")

    current = records_by_entity(db, run.id)
    if not current:
        raise HTTPException(status_code=400, detail="This run has no extracted records")

    # Find the baseline run
    baseline_id = payload.baseline_run_id
    baseline = {}
    if baseline_id is not None:
        if db.get(Run, baseline_id) is None:
            raise HTTPException(status_code=404, detail="Baseline run not found")
        baseline = records_by_entity(db, baseline_id)
    else:
        earlier = (
            db.query(Run)
            .filter(Run.task_id == run.task_id, Run.id < run.id)
            .order_by(Run.id.desc())
            .all()
        )
        for r in earlier:
            found = records_by_entity(db, r.id)
            if found:
                baseline_id, baseline = r.id, found
                break

    # Re-running compare replaces the old results for this run
    db.query(Comparison).filter(Comparison.run_id == run.id).delete()

    rows = []
    for entity, rec in current.items():
        if entity not in baseline:
            rows.append(Comparison(run_id=run.id, entity=entity, change_type="new",
                                   detail="Not present in baseline", confidence=rec.confidence))
            continue
        old = baseline[entity]
        result = classify(json.loads(old.data), json.loads(rec.data))
        if result:
            change_class, detail = result
            rows.append(Comparison(run_id=run.id, entity=entity, change_type="changed",
                                   change_class=change_class, detail=detail,
                                   confidence=min(old.confidence, rec.confidence)))
    for entity, old in baseline.items():
        if entity not in current:
            rows.append(Comparison(run_id=run.id, entity=entity, change_type="removed",
                                   detail="Present in baseline, missing now", confidence=old.confidence))

    db.add_all(rows)
    message = f"Compared with run {baseline_id}: {len(rows)} change(s)" if baseline_id else \
        f"No baseline found: {len(rows)} new record(s)"
    add_log(run, message)
    run.updated_at = datetime.utcnow()
    db.add(RunLog(run_id=run.id, state=run.state, message=message))
    db.commit()
    for r in rows:
        db.refresh(r)

    return CompareOut(
        run_id=run.id,
        baseline_run_id=baseline_id,
        total=len(rows),
        new=sum(r.change_type == "new" for r in rows),
        removed=sum(r.change_type == "removed" for r in rows),
        changed=sum(r.change_type == "changed" for r in rows),
        comparisons=[ComparisonOut(
            id=r.id, run_id=r.run_id, entity=r.entity, change_type=r.change_type,
            change_class=r.change_class, detail=r.detail, confidence=r.confidence,
            created_at=r.created_at) for r in rows],
    )