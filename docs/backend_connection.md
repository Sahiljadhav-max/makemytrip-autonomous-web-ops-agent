# How the backend runs the engine

The backend does not do any browsing, extracting or comparing. It calls the engine
(`agents.run.run_workflow`) and saves what the engine returns into the database.

```
Frontend --> POST /api/tasks      create a task
         --> POST /api/plans      create a plan. Its steps say WHAT to run (see below)
         --> POST /api/runs       create a run (state: running)
         --> POST /api/runs/{id}/execute    start the engine. Returns at once (202)
         --> GET  /api/runs/{id}            poll until state is completed, pending_review or failed
         --> GET  /api/runs/{id}/result     records, changes and report in one call
         --> POST /api/feedback             accept / reject a change (use the change's `id`)
```

## What goes in the plan

The plan needs ONE step with a `workflow` and a `url`. The task templates in
`sample_task_templates.json` already hold both (`workflow` and `target_pages`).

```json
{ "task_id": 1,
  "steps": [ { "action": "open_page", "workflow": "offers", "url": "http://localhost:8000/v2/offers.html" } ] }
```

`workflow` is one of `offers`, `hotels`, `campaigns`. The URL must be on the allowlist
(`ALLOWED_DOMAINS`), or the run fails with `policy_restriction`.

## What happens inside `execute`

| Run state | What the backend does |
|---|---|
| `running` | Calls the engine (opens the page, extracts, compares). This takes a few seconds. |
| `extracting` | Saves the records (same code as `POST /api/extract`) |
| `comparing` | Saves the changes (same code as `POST /api/compare`) |
| `completed` / `pending_review` | Saves the text report in the run's `summary` |
| `failed` | `failure_reason` holds `error_type: detail`, for example `policy_restriction: 'example.com' is not on the allowlist` |

The first run of a workflow has nothing to compare with: it ends `completed`, `baseline` is `true`,
and `changes` is empty. Run it a second time to get changes.

## What `GET /api/runs/{id}/result` returns

```json
{ "run": { "id": 2, "state": "pending_review", "failure_reason": "", "step_log": [ ... ], "summary": "Competitor offer report..." },
  "baseline": false,
  "report": "Competitor offer report: SkyNest Holidays\n...",
  "records": [ ... ],
  "changes": [ ... ] }
```

A record (the TEAM CONTRACT shape, as saved by `/api/extract`):

```json
{"id": 7, "run_id": 2, "workflow": "offers", "entity": "Goa Year-End Escape",
 "observed_value": "Up to 25% off", "value_type": "percent", "numeric_value": 25.0, "currency": null,
 "snippet": "Goa Year-End Escape Up to 25% off Valid till 31 Dec 2026",
 "source_url": "http://localhost:8000/v2/offers.html", "confidence": 0.95, "needs_review": false,
 "validation_notes": [], "observed_at": "2026-11-18T12:35:36", "data": {"valid_till": "2026-12-31"}}
```

A change (`id` is what `POST /api/feedback` needs as `comparison_id`):

```json
{"id": 1, "run_id": 2, "entity": "Diwali Flash Sale", "kind": "new",
 "detail": "New offer: Up to 30% off", "confidence": 0.95}
```

`kind` is one of `new`, `changed`, `removed`, `missing_data`, `noise`, `formatting`, `unchanged`.
Feedback decisions are `accepted`, `rejected`, `corrected`.

## How to run it locally

From the repo root, in a venv with BOTH `backend/requirements.txt` and `agents/requirements.txt` installed,
then `playwright install chromium`:

```
python -m http.server 8000 --directory mock_site     # terminal 1: the mock website
cd backend
uvicorn main:app --port 8001                         # terminal 2: the API. Start it from the backend folder.
```

Open http://127.0.0.1:8001/docs to try the endpoints.

**Windows: do not add `--reload`.** On Windows, uvicorn's reload mode switches Python to an event loop
that cannot start the browser, so every run would fail. Start it without `--reload` (restart it by hand after
changing code). This was tested on Linux; the first Windows run is the check.

## Known limits

- The run state only updates after the engine finishes (a few seconds in `running`, then it moves quickly).
  Live progress needs a small callback in the engine.
- The engine still keeps its "previous run" memory in files (`data/snapshots/`), not in the database.
  On hosting that wipes the disk, every workflow would say "baseline saved" again.
- Tested with SQLite. Run it once against Supabase before relying on it.
- `GET /api/runs/{id}/baseline` is a separate, older comparison. The screens should use `/result`.
