# Data Contract v1.1

**Status:** FROZEN. Changes need agreement from the whole team (CONTRIBUTING.md rule 5).
**Owner:** Sahil Jadhav (leader).

## Source of truth (read this first)

1. **This document is the source of truth.** If anything else disagrees with it, this document wins and the other thing gets fixed.
2. The engine's code implements it and tests enforce it:
   - `extraction/schemas/contract.py`: builds the records and changes exactly as sections 4 and 7 describe.
   - `extraction/validators/contract_check.py`: checks a record or batch against sections 4 and 5.
   - `tests/extraction_tests/test_contract_records.py`: fails if the engine ever stops following this document.
3. The backend (`backend/schemas.py`, `backend/api/`) implements sections 3, 6, 7 and 8.

If you find a disagreement, tell Sahil. Don't "fix" it silently on one side.

### Changes since v1.0
| What | Change |
|---|---|
| Run states | `extracting -> completed` (baseline runs, nothing to compare) and `comparing -> completed / pending_review` are now allowed. See section 3 |
| Extract response | Now `{run_id, total, needs_review_count, records}` (was `saved` / `needs_review`). See section 6 |
| Summary | Sent in the same `POST /api/runs/{id}/state` call as the final state. See section 9 |
| Changes | `POST /api/compare` carries the engine's own list of changes. See section 7 |

This is the single source of truth for how the browser/extraction engine, the backend and the AI agent talk to each other. If your code and this file disagree, fix the code or ask to change this file.

---

## 1. Who does what

| Part | Owner | Responsibility |
|---|---|---|
| Browser + extraction + comparison engine (`run.py`, `workflows/`) | Sahil | Visits allowed pages, extracts records, compares with the previous snapshot, builds the rule-based report |
| Backend API + database | Sandhya | Issues IDs, validates state changes, stores everything |
| AI agent (planner, reasoning loop, summaries) | Yash | Builds the plan, decides rerun / review / complete, writes the summary using the local Ollama model |

**Extraction already exists** (the `extract_*.py` files). The AI side consumes its output and does not replace it.

---

## 2. The flow and IDs

```
POST /api/tasks  ->  POST /api/plans  ->  POST /api/runs   (returns run_id)
        run_id is passed through every step below
Engine: browse -> POST /api/extract -> compare -> POST /api/runs/{id}/state ... -> completed
```

- **The backend creates `run_id`** (an integer) when `POST /api/runs` is called. Nobody else invents run IDs.
- The same `run_id` is used in browser logs, extraction records, comparisons, feedback and reports.

---

## 3. Run states

States: `running`, `extracting`, `comparing`, `reasoning`, `completed`, `failed`, `pending_review`.

Changed through `POST /api/runs/{id}/state` with `{ "state": "...", "message": "..." }`. The backend validates every move and returns **400** for an illegal one.

| From | Allowed next states |
|---|---|
| `running` | `extracting`, `failed` |
| `extracting` | `comparing`, `completed`, `failed`, `pending_review` |
| `comparing` | `reasoning`, `completed`, `failed`, `pending_review` |
| `reasoning` | `completed`, `failed`, `pending_review` |
| `pending_review` | `completed`, `failed` |
| `completed`, `failed` | none (final) |

Normal paths the engine takes:
- **First run of a workflow (baseline, nothing to compare):** `running -> extracting -> completed`
- **Later runs:** `running -> extracting -> comparing -> completed` or `pending_review`
- **Failure at any point:** `... -> failed`

`reasoning` is reserved for Yash's reasoning loop and may be inserted between `comparing` and the end.

When moving to `failed`, `message` is required and is stored as the failure reason.

**Failure reasons** (`error_type`, put it at the start of `message`, for example `policy_restriction: 'example.com' is not on the allowlist`):
`policy_restriction`, `source_unavailable`, `layout_changed`, `extraction_failed`, `model_response_invalid`, `unknown_workflow`, `unexpected_error`.

---

## 4. Extraction record

One record = one extracted item (one hotel, one offer, one campaign).

| Field | Type | Required | Meaning |
|---|---|---|---|
| `entity` | string | yes | Name of the item, for example "Goa Year-End Escape" |
| `source_url` | string | yes | Page the item was read from |
| `observed_value` | string | yes | The value exactly as shown on the page, for example "Up to 25% off" |
| `value_type` | string | yes | `price`, `percent`, `flat`, `text`, `date` or `availability` |
| `numeric_value` | number or null | no | Parsed number, for example 7800 or 25. Null if there is none |
| `currency` | string or null | no | `INR` for prices, otherwise null |
| `snippet` | string | yes | The visible text of the card, kept as evidence |
| `confidence` | number 0 to 1 | yes | See section 5 |
| `needs_review` | boolean | yes | True when `confidence < 0.7` |
| `validation_notes` | list of strings | yes | Warnings found during extraction. Empty list if none |
| `observed_at` | ISO datetime string | yes | When the page was read |
| `data` | JSON object | no | Workflow-specific extras (see below) |

**What goes in `data`** (only things that do not fit the fields above):

- offers: `{ "valid_till": "2026-12-15" }`
- hotels: `{ "city": "Goa", "room": "Deluxe Room", "availability": "available" }`
- campaigns: `{ "slug": "diwali-dhamaka", "headline": "...", "cta": "...", "placement": "Homepage hero", "valid_till": "2026-11-12" }`

`entity` plus `data.room` (hotels) or `data.slug` (campaigns) identifies an item between runs.

---

## 5. Confidence (rule-based)

Confidence is **rule-based extraction reliability**, not a number guessed by a language model.

| Situation | Confidence |
|---|---|
| All key fields read cleanly | 0.95 |
| A secondary field (such as a date) is unreadable | 0.6 |
| A key field (price or discount) is missing or unreadable | 0.3 to 0.4 |

`needs_review = true` when confidence is below **0.7**. Low-confidence records are flagged, never silently included in a final conclusion.

---

## 6. Request: sending records

`POST /api/extract`, one request per extraction batch.

```json
{
  "run_id": 7,
  "workflow": "hotels",
  "records": [
    {
      "entity": "Seaside Resort Goa (Deluxe Room)",
      "source_url": "http://localhost:8000/v2/hotels.html",
      "observed_value": "Rs 7,800 per night",
      "value_type": "price",
      "numeric_value": 7800,
      "currency": "INR",
      "snippet": "Seaside Resort Goa, Goa. Deluxe Room. Rs 7,800 per night. Available",
      "confidence": 0.95,
      "needs_review": false,
      "validation_notes": [],
      "observed_at": "2026-11-17T10:30:00",
      "data": { "city": "Goa", "room": "Deluxe Room", "availability": "available" }
    },
    {
      "entity": "Lakeview Ooty (Cottage)",
      "source_url": "http://localhost:8000/v2/hotels.html",
      "observed_value": "Rs 4,800 per night",
      "value_type": "price",
      "numeric_value": 4800,
      "currency": "INR",
      "snippet": "Lakeview Ooty, Ooty. Cottage. Rs 4,800 per night. Available",
      "confidence": 0.4,
      "needs_review": true,
      "validation_notes": ["previous price was 'Price on request'"],
      "observed_at": "2026-11-17T10:30:00",
      "data": { "city": "Ooty", "room": "Cottage", "availability": "available" }
    }
  ]
}
```

`workflow` is one of `offers`, `hotels`, `campaigns` (more can be added later).

**Response (201):** `{ "run_id": 7, "total": 2, "needs_review_count": 1, "records": [ ... ] }`
**Errors:** 404 if the run does not exist, 422 if a record breaks the rules above.

---

## 7. Change (comparison result)

Produced by the engine and sent with `POST /api/compare`, body `{ "run_id": 7, "changes": [ ... ] }`. The backend stores them in the `comparisons` table. The backend does not decide what counts as a change, the engine does.

| Field | Type | Meaning |
|---|---|---|
| `run_id` | integer | The run |
| `entity` | string | Item the change is about |
| `kind` | string | `new`, `removed`, `changed`, `missing_data`, `noise`, `formatting` or `unchanged` |
| `detail` | string | Plain-English description, for example "price Rs 6,500 -> Rs 7,800 (+20.0%)" |
| `confidence` | number 0 to 1 | Same rule as section 5 |

How `kind` is used:

- **Business-relevant** (shown in the report): `new`, `removed`, `changed`
- **Needs a human** (goes to `pending_review`): `missing_data`
- **Ignored** (counted but not reported): `noise` (tiny price move), `formatting` (same content, different style), `unchanged`

---

## 8. Reviewer feedback

`POST /api/feedback`

```json
{ "run_id": 7, "comparison_id": 12, "reviewer": "Sahil", "decision": "accepted", "note": "Confirmed on the page" }
```

`decision` is `accepted`, `rejected` or `corrected`. `comparison_id` and `note` are optional.

---

## 9. Run summary

The summary is sent in the same `POST /api/runs/{id}/state` call as the final state (`completed`, `pending_review`), as `{ "state": "...", "message": "...", "summary": "..." }`. It is stored in `runs.summary`. It must say: what changed, why it matters, which items need confirmation and who should respond. Every claim must be traceable to a record or change above.

---

## 10. Rules everyone follows

1. Never invent a `run_id`. Use the one the backend returned.
2. Send state changes in the order shown in section 3.
3. Never put secrets, passwords or database URLs in any request, log or file in the repo.
4. Keep field names exactly as written here (lowercase, underscores).
5. Anything not in this file is not part of the contract yet. Ask before assuming.
