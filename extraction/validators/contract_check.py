"""Checks a contract record against the rules in contracts/extraction_contract.md, section 4.
Returns a list of problems (empty list = the record is valid)."""
from datetime import datetime

from extraction.schemas.contract import NEEDS_REVIEW_BELOW

VALUE_TYPES = {"price", "percent", "flat", "text", "date", "availability"}
REQUIRED_TEXT = ("entity", "source_url", "observed_value", "value_type", "snippet", "observed_at")


def check_record(rec):
    problems = []

    for field in REQUIRED_TEXT:
        if field not in rec:
            problems.append(f"missing field '{field}'")
        elif not isinstance(rec[field], str):
            problems.append(f"'{field}' must be text")
    if not rec.get("entity"):
        problems.append("'entity' must not be empty")

    if rec.get("value_type") not in VALUE_TYPES:
        problems.append(f"unknown value_type '{rec.get('value_type')}'")

    confidence = rec.get("confidence")
    if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
        problems.append("'confidence' must be a number from 0 to 1")
    elif rec.get("needs_review") != (confidence < NEEDS_REVIEW_BELOW):
        problems.append(f"'needs_review' must be {confidence < NEEDS_REVIEW_BELOW} when confidence is {confidence}")

    numeric = rec.get("numeric_value")
    if numeric is not None and (not isinstance(numeric, (int, float)) or isinstance(numeric, bool)):
        problems.append("'numeric_value' must be a number or null")

    currency = rec.get("currency")
    if currency is not None and not isinstance(currency, str):
        problems.append("'currency' must be text or null")

    notes = rec.get("validation_notes")
    if not isinstance(notes, list) or not all(isinstance(n, str) for n in notes):
        problems.append("'validation_notes' must be a list of text")

    if not isinstance(rec.get("data", {}), dict):
        problems.append("'data' must be an object")

    try:
        datetime.fromisoformat(rec.get("observed_at", ""))
    except (TypeError, ValueError):
        problems.append("'observed_at' must be an ISO date-time")

    return problems


def check_batch(batch):
    """Validate a whole POST /api/extract body. Returns {record_number: [problems]} for bad records."""
    problems = {}
    if "run_id" not in batch:
        problems["batch"] = ["missing 'run_id'"]
    if batch.get("workflow") not in ("offers", "hotels", "campaigns"):
        problems.setdefault("batch", []).append(f"unknown workflow '{batch.get('workflow')}'")
    for i, rec in enumerate(batch.get("records", [])):
        found = check_record(rec)
        if found:
            problems[i] = found
    return problems
