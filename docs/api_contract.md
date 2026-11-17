# API and data contract (for frontend and backend)

This document describes **what the workflow engine returns** and **how the screens should show it**.
The sample files in `docs/samples/` are REAL engine output (generated from the mock site), so the frontend
can build against them today and switch to the API later.

> **Status key.** *Exists* = already in `backend/`. *Proposed* = not built yet, to be agreed with the backend owner.

## 1. How the parts connect

```
Frontend  <--HTTP-->  Backend (FastAPI + database)  --calls-->  Engine: agents.run.run_workflow(workflow, url, run_id)
```

The engine opens the page, extracts records, compares them with the previous run, and returns ONE result object
(section 4). The backend stores it; the frontend displays it. The frontend never talks to the engine directly.

## 2. Endpoints

**Exists** (see `/docs` on the running backend for exact request bodies):

| Method and path | Purpose |
|---|---|
| `GET /health` | Health check |
| `POST /api/tasks`, `GET /api/tasks` | Create / list tasks |
| `POST /api/plans`, `GET /api/plans/{id}` | Create / read a plan |
| `POST /api/plans/{id}/approve` | Approve a plan |
| `POST /api/runs` | Start a run (needs an approved plan) |
| `GET /api/runs/{id}` | Run state. Fields: `id, task_id, plan_id, state, failure_reason, step_log[{time,state,message}], started_at, updated_at` |
| `POST /api/runs/{id}/state` | Change a run's state |

**Proposed** (needed for the screens):

| Method and path | Purpose |
|---|---|
| `GET /api/workflows` | `["campaigns","hotels","offers"]` (from `available_workflows()`), for the intake dropdown |
| `GET /api/runs/{id}/result` | The result object from section 4 (records, changes, report) |
| `POST /api/feedback` | Reviewer decision on one change: `{run_id, change_name, decision: "accept"\|"reject"\|"correct", note}` |
| `GET /api/runs/{id}/evidence` | Screenshot (PNG) the engine saved for this run |
| `GET /api/stats` | Numbers for the dashboard (section 7) |

Frontend tip: keep the backend address in one setting (for example `API_BASE_URL`), never in the code.
Poll `GET /api/runs/{id}` every 2-3 seconds until `state` is `completed`, `pending_review` or `failed`.

## 3. Run states

| State | Meaning | Show as |
|---|---|---|
| `created` | Engine log only (backend runs start at `running`) | not shown |
| `running` | Opening the page | In progress |
| `extracting` | Reading the records | In progress |
| `comparing` | Comparing with the previous run | In progress |
| `completed` | Finished, nothing needs a human | Done |
| `pending_review` | Finished, but some items need a human to confirm | Needs review |
| `failed` | Stopped. See `error_type` and `detail` | Failed |

## 4. The result object (what one finished run returns)

```json
{
  "run_id": 12,
  "workflow": "offers",
  "url": "http://localhost:8000/v2/offers.html",
  "state": "pending_review",
  "baseline": false,
  "records": [ ... ],
  "changes": [ ... ],
  "report": "Competitor offer report: SkyNest Holidays\n..."
}
```

| Field | Notes |
|---|---|
| `baseline` | `true` on the FIRST run of a workflow. Then `changes` is `[]` and `report` is `null`: show "Baseline saved, run again to see changes". |
| `records` | What the page showed now. Fields differ per workflow (section 5). |
| `changes` | One row per item compared with the previous run (section 6). |
| `report` | Plain text with line breaks. Show it as preformatted text. |

`null` means "unknown / not stated". Dates are ISO strings (`2026-12-31`). Timestamps are local time, no timezone.

## 5. Record fields per workflow

Every record also has `source_url`, `timestamp`, `confidence` (0 to 1) and `notes` (list of reasons for doubt).
Fields ending in `_norm` are internal. Do not display them.

| Workflow | Fields to display |
|---|---|
| **offers** | `name`, `discount_text` (also `discount_type` percent/flat and `discount_value`), `valid_till` |
| **hotels** | `name`, `room`, `city`, `price` (number) with `price_text`, `currency`, `availability` (`available`, `sold_out`, `unknown`) |
| **campaigns** | `headline`, `offer_text`, `cta` (button text), `placement`, `discount_value`, `valid_text` / `valid_till` |

**Confidence:** below **0.7** means the engine is unsure. Show a "Needs review" badge and the `notes`. Show the number with 2 decimals.

## 6. Change rows

```json
{ "name": "Goa Year-End Escape", "kind": "changed",
  "detail": "discount Up to 15% off -> Up to 25% off", "confidence": 0.95 }
```

`name` and `detail` are ready to display as written.

| `kind` | Meaning | Suggested label | Group |
|---|---|---|---|
| `new` | Appeared since last run | New | What changed |
| `changed` | Value changed | Changed | What changed |
| `removed` | Disappeared | Removed | What changed |
| `missing_data` | Old or new value was unknown, so it cannot be judged | Needs confirmation | Needs a human |
| `noise` | Hotels: price moved less than 5% | Small move (ignored) | Ignored |
| `formatting` | Campaigns: only capital letters or spacing differ | Formatting only (ignored) | Ignored |
| `unchanged` | Same as before | No change | Ignored |

Grouping rule (same as the report): a row goes to **Needs a human** if `kind` is `missing_data` OR `confidence < 0.7`.
Otherwise `new`, `changed`, `removed` go to **What changed**. The rest are **Ignored**; show them collapsed, with a count.

## 7. Failed runs

A failed run returns `state: "failed"`, an `error_type` and a `detail` (see `docs/samples/failures.json`).

| `error_type` | Suggested message |
|---|---|
| `policy_restriction` | "This site is not on the approved list, so it was not opened." |
| `source_unavailable` | "The page could not be opened (down, not found, or timed out)." |
| `layout_changed` | "The page opened but no data could be read. Its layout probably changed." |
| `unknown_workflow` | "That workflow does not exist." |
| `unexpected_error` | "Something went wrong. See the details." |

Always show `detail` underneath, and offer a "Run again" button.

## 8. What each screen needs

| Screen | Data |
|---|---|
| 1. Task Intake | `GET /api/workflows`, then a URL and frequency. Create the task. |
| 2. Plan Review | The plan (steps, source domain, risks) with Approve / Reject. |
| 3. Run Monitor | `state` and `step_log` from `GET /api/runs/{id}`, polled. Show `failure_reason` if failed. |
| 4. Extracted Data Review | `records` (section 5), confidence badges, `notes`, the screenshot. |
| 5. Insight Summary | `changes` by group (section 6) and the `report` text, with accept / reject buttons. |
| 6. Operations Dashboard | See below. |

**Dashboard numbers** (from the database, not from the engine): runs completed vs failed, failure reasons counted by
`error_type`, share of records under 0.7 confidence, and reviewer accept vs reject counts.
Note: "extraction accuracy" cannot be measured without correct answers, so do not show it.

## 9. Sample files (`docs/samples/`)

| File | Contents |
|---|---|
| `offers_baseline.json`, `hotels_baseline.json`, `campaigns_baseline.json` | First run: `baseline: true`, records only |
| `offers_comparison.json`, `hotels_comparison.json`, `campaigns_comparison.json` | Second run: records, changes and report, state `pending_review` |
| `failures.json` | One example of each failure type |

The comparison samples contain every `kind` in section 6 between them, so they cover all the cases the screens must handle.
Regenerate them after editing the mock pages (see `docs/engine_quickstart.md` to run the engine).
