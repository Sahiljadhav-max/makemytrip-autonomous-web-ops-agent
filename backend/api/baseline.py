from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import ExtractedRecord, Run

router = APIRouter(prefix="/api/runs", tags=["baseline"])

FIELDS = ["observed_value", "numeric_value", "currency", "snippet"]


class BaselineChange(BaseModel):
    entity: str
    change_type: str
    change_class: str
    detail: str
    confidence: float


class BaselineOut(BaseModel):
    run_id: int
    baseline_run_id: int | None
    total: int
    new: int
    removed: int
    changed: int
    changes: list[BaselineChange]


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
    if value is None:
        return ""
    return " ".join(str(value).lower().split())


def classify(old_rec, new_rec):
    """Returns (change_class, detail) or None if nothing changed."""
    old = {k: getattr(old_rec, k) for k in FIELDS}
    new = {k: getattr(new_rec, k) for k in FIELDS}
    if old == new:
        return None
    missing = [k for k in FIELDS if old[k] is not None and new[k] is None]
    if missing:
        return "missing_data", "Missing now: " + ", ".join(missing)
    changed_keys = [k for k in FIELDS if norm(old[k]) != norm(new[k])]
    if not changed_keys:
        return "formatting", "Only spacing or letter case changed"
    if "numeric_value" in changed_keys:
        currency = new["currency"] or ""
        return "price_change", f"{old['numeric_value']} to {new['numeric_value']} {currency}".strip()
    if "observed_value" in changed_keys or "snippet" in changed_keys:
        return "offer_change", "Changed: " + ", ".join(changed_keys)
    return "other_change", "Changed: " + ", ".join(changed_keys)


@router.get("/{run_id}/baseline", response_model=BaselineOut)
def get_baseline(run_id: int, baseline_run_id: int | None = None, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    current = records_by_entity(db, run.id)
    if not current:
        raise HTTPException(status_code=400, detail="This run has no extracted records")

    # Find the baseline run
    baseline_id = baseline_run_id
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

    changes = []
    for entity, rec in current.items():
        if entity not in baseline:
            changes.append(BaselineChange(entity=entity, change_type="new", change_class="",
                                          detail="Not present in baseline", confidence=rec.confidence))
            continue
        old = baseline[entity]
        result = classify(old, rec)
        if result:
            change_class, detail = result
            changes.append(BaselineChange(entity=entity, change_type="changed", change_class=change_class,
                                          detail=detail, confidence=min(old.confidence, rec.confidence)))
    for entity, old in baseline.items():
        if entity not in current:
            changes.append(BaselineChange(entity=entity, change_type="removed", change_class="",
                                          detail="Present in baseline, missing now", confidence=old.confidence))

    return BaselineOut(
        run_id=run.id,
        baseline_run_id=baseline_id,
        total=len(changes),
        new=sum(c.change_type == "new" for c in changes),
        removed=sum(c.change_type == "removed" for c in changes),
        changed=sum(c.change_type == "changed" for c in changes),
        changes=changes,
    )