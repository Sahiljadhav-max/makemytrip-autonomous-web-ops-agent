"""Turns the engine's native records and changes into the TEAM CONTRACT format
(see contracts/extraction_contract.md, sections 4, 6 and 7).

Why an adapter instead of changing the extractors? The compare logic reads the native
records (price, discount_value, *_norm ...). Leaving those untouched means the contract
format can change without risking the change detection.
"""

# Confidence below this goes to a human. Same number as the contract, section 5.
NEEDS_REVIEW_BELOW = 0.7


def _value_type(discount_type):
    """Offers and campaigns: 'percent' or 'flat' when a number was found, otherwise 'text'."""
    return discount_type if discount_type in ("percent", "flat") else "text"


def _common(rec):
    confidence = rec.get("confidence", 0.0)
    return {
        "source_url": rec.get("source_url", ""),
        "snippet": rec.get("snippet", ""),
        "confidence": confidence,
        "needs_review": confidence < NEEDS_REVIEW_BELOW,
        "validation_notes": list(rec.get("notes", [])),
        "observed_at": rec.get("timestamp", ""),
    }


def _offer(rec):
    kind = _value_type(rec.get("discount_type"))
    return {
        "entity": rec["name"],
        "observed_value": rec.get("discount_text", ""),
        "value_type": kind,
        "numeric_value": rec.get("discount_value"),
        "currency": "INR" if kind == "flat" else None,
        "data": {"valid_till": rec.get("valid_till")},
    }


def _hotel(rec):
    return {
        "entity": f"{rec['name']} ({rec['room']})",
        "observed_value": rec.get("price_text", ""),
        "value_type": "price",
        "numeric_value": rec.get("price"),
        "currency": rec.get("currency", "INR"),
        "data": {"city": rec.get("city"), "room": rec.get("room"),
                 "availability": rec.get("availability")},
    }


def _campaign(rec):
    kind = _value_type(rec.get("discount_type"))
    return {
        "entity": rec.get("headline") or rec.get("slug", ""),
        "observed_value": rec.get("offer_text", ""),
        "value_type": kind,
        "numeric_value": rec.get("discount_value"),
        "currency": "INR" if kind == "flat" else None,
        "data": {"slug": rec.get("slug"), "headline": rec.get("headline"),
                 "cta": rec.get("cta"), "placement": rec.get("placement"),
                 "valid_till": rec.get("valid_till")},
    }


_BUILDERS = {"offers": _offer, "hotels": _hotel, "campaigns": _campaign}


def to_contract_record(workflow, rec):
    """One native record -> one contract record (contract section 4)."""
    if workflow not in _BUILDERS:
        raise ValueError(f"no contract mapping for workflow '{workflow}'")
    return {**_BUILDERS[workflow](rec), **_common(rec)}


def to_contract_batch(run_id, workflow, records):
    """The body of POST /api/extract (contract section 6)."""
    return {"run_id": run_id, "workflow": workflow,
            "records": [to_contract_record(workflow, r) for r in records]}


def to_contract_changes(run_id, changes):
    """The body for sending changes to the backend (contract section 7)."""
    return {"run_id": run_id,
            "changes": [{"entity": c["name"], "kind": c["kind"],
                         "detail": c["detail"], "confidence": c["confidence"]}
                        for c in changes]}
