# API contract (frontend and backend)

Everything here describes what the **running backend actually returns**. The files in `docs/samples/` are real
API responses (a real browser, the mock site, the real database), so build the screens against them first and switch to
the live API later by changing one setting (the API address).

> This replaces the earlier version of this file. The records are now in the TEAM CONTRACT shape (section 5),
> and failures arrive as a failed run, not as a separate error object (section 7).

## 1. The flow, call by call

| # | Call | Body (example) | You get |
|---|---|---|---|
| 1 | `POST /api/tasks` | `{"name": "Competitor offers", "objective": "Track SkyNest offers", "target_domains": ["localhost"]}` | the task, with `id` |
| 2 | `POST /api/plans` | `{"task_id": 1, "steps": [{"action": "open_page", "workflow": "offers", "url": "http://localhost:8000/v2/offers.html"}]}` | the plan, with `id`. `approved` is `true` unless you sent `"requires_approval": true` |
| 2b | `POST /api/plans/{id}/approve` | none | only needed when the plan asked for approval (the Plan Review screen) |
| 3 | `POST /api/runs` | `{"plan_id": 1}` | the run, `state: "running"` |
| 4 | `POST /api/runs/{id}/execute` | none | `202` at once. The engine now works in the background (about 2 to 5 seconds). |
| 5 | `GET /api/runs/{id}` | none | poll every 2 seconds until `state` is `completed`, `pending_review` or `failed` |
| 6 | `GET /api/runs/{id}/result` | none | records, changes and report in one object (section 4) |
| 7 | `POST /api/feedback` | `{"run_id": 2, "comparison_id": 5, "reviewer": "Sahil", "decision": "accepted", "note": ""}` | `201` |

Other endpoints: `GET /api/tasks`, `GET /api/plans/{id}`, `GET /api/runs` (all runs, newest first, for run history),
`POST /api/runs/{id}/state` (internal). **Rerun** = repeat steps 3 and 4 with the same `plan_id`.

The plan decides what runs: it needs ONE step with a `workflow` (`offers`, `hotels` or `campaigns`) and a `url`.
Only approved addresses work (`localhost` for the mock site). Anything else fails with `policy_restriction`.

The exact request fields are always visible at `/docs` on the running backend.

## 2. Run states

| `state` | Meaning | Show as |
|---|---|---|
| `running` | Created, or the engine is working | In progress |
| `extracting`, `comparing` | Short steps inside the engine | In progress |
| `completed` | Finished, nothing needs a human | Done |
| `pending_review` | Finished, but at least one item needs a human | Needs review |
| `failed` | Stopped. See `failure_reason` | Failed |

`step_log` is a list of `{time, state, message}`. Show it on the Run Monitor screen. The state only moves after the
engine finishes, so expect "In progress" for a few seconds, then a quick jump to the end.

## 3. The run object

```json
{ "id": 2, "task_id": 1, "plan_id": 2, "state": "pending_review", "failure_reason": "",
  "step_log": [ {"time": "2026-11-19T07:04:16.789311", "state": "running", "message": "Engine started"} ],
  "started_at": "...", "updated_at": "...", "summary": "Competitor offer report: SkyNest Holidays\n..." }
```

`summary` holds the text report once the run has finished.

## 4. The result object: `GET /api/runs/{id}/result`

```json
{ "run": { ...the run object... },
  "baseline": false,
  "report": "Competitor offer report: ...",
  "records": [ ... ],
  "changes": [ ... ] }
```

- `baseline: true` means this was the **first run of that workflow**. There is nothing to compare, so `changes` is `[]`.
  Show "Baseline saved. Run it again to see changes."
- The engine remembers the previous run **per workflow**, not per task. A second task on the same workflow is
  compared with the last run of that workflow.
- `report` is plain text with line breaks. Show it as preformatted text.

## 5. Records

```json
{ "id": 7, "run_id": 2, "workflow": "offers", "entity": "Goa Year-End Escape",
  "observed_value": "Up to 25% off", "value_type": "percent", "numeric_value": 25.0, "currency": null,
  "snippet": "Goa Year-End Escape Up to 25% off Valid till 31 Dec 2026",
  "source_url": "http://localhost:8000/v2/offers.html", "confidence": 0.95, "needs_review": false,
  "validation_notes": [], "observed_at": "2026-11-19T07:04:18", "data": { "valid_till": "2026-12-31" } }
```

| Field | Meaning |
|---|---|
| `entity` | What the row is about. Show it as the row title. |
| `observed_value` | The text as seen on the page |
| `value_type` | `percent`, `flat`, `price` or `text` |
| `numeric_value`, `currency` | The cleaned number (or `null` if the page had none), and `INR` when it is money |
| `snippet` | The visible text of the card. Show it as the evidence line. |
| `confidence`, `needs_review` | `needs_review` is `true` when confidence is under **0.7**. Show a "Needs review" badge. |
| `validation_notes` | Reasons for doubt, as a list of text |
| `data` | Extra fields that differ per workflow (below) |

| Workflow | `entity` | `observed_value` | `data` |
|---|---|---|---|
| offers | offer name | the discount text | `valid_till` |
| hotels | `Hotel (Room)` | the price text | `city`, `room`, `availability` (`available`, `sold_out`, `unknown`) |
| campaigns | headline | the offer text | `slug`, `headline`, `cta` (button text), `placement`, `valid_till` |

`null` means "unknown". Dates are ISO text (`2026-12-31`). Times have no timezone.

## 6. Changes

```json
{ "id": 1, "run_id": 2, "entity": "Diwali Flash Sale", "kind": "new",
  "detail": "New offer: Up to 30% off", "confidence": 0.95, "created_at": "..." }
```

`entity` and `detail` are ready to display as written. **`id` is the `comparison_id` for feedback.**

| `kind` | Meaning | Suggested label | Group |
|---|---|---|---|
| `new` | Appeared since last run | New | What changed |
| `changed` | A value changed | Changed | What changed |
| `removed` | Disappeared | Removed | What changed |
| `missing_data` | The old or new value was unknown, so it cannot be judged | Needs confirmation | Needs a human |
| `noise` | Hotels: price moved less than 5% | Small move (ignored) | Ignored |
| `formatting` | Campaigns: only capitals or spacing differ | Formatting only (ignored) | Ignored |
| `unchanged` | Same as before | No change | Ignored |

**Grouping rule** (same as the report): a change goes to **Needs a human** if `kind` is `missing_data` OR
`confidence < 0.7`. Otherwise `new`, `changed` and `removed` go to **What changed**. Everything else is **Ignored**:
show it collapsed, with a count.

Feedback `decision` is `accepted`, `rejected` or `corrected`. `comparison_id` and `note` are optional.

## 7. Failed runs

A failure is a run with `state: "failed"`. Its `failure_reason` is `error_type: detail`.
There is no result to show, so show the reason and a **Run again** button.

| Text before the first colon | Suggested message |
|---|---|
| `policy_restriction` | "This address is not on the approved list, so it was not opened." |
| `source_unavailable` | "The page could not be opened (down, not found, or timed out)." |
| `layout_changed` | "The page opened but no data could be read. Its layout probably changed." |
| `unexpected_error` | "Something went wrong inside the engine." |
| (no prefix) | "The plan has no step with a workflow and a URL." Show the text as it is. |

Always show the full `failure_reason` underneath. Examples: `docs/samples/failed_runs.json`.

## 8. What each screen needs

| Screen | Uses |
|---|---|
| 1. Task Intake | `POST /api/tasks` |
| 2. Plan Review | `POST /api/plans` (with `"requires_approval": true`), show the `steps`, then `POST /api/plans/{id}/approve` |
| 3. Run Monitor | steps 3 to 5 above. Show `state`, `step_log`, `failure_reason`. |
| 4. Extracted Data Review | `records` (section 5), with confidence badges and `validation_notes` |
| 5. Insight Summary | `changes` in three groups (section 6), `report`, and accept / reject buttons (`POST /api/feedback`) |
| 6. Operations Dashboard | `GET /api/runs`: count by `state`, and failure reasons by the text before the colon |
| Run history | `GET /api/runs`, with a Rerun button |

**Not available yet:** there is no screenshot endpoint, and no `GET /api/feedback`, so the dashboard cannot
show accept / reject counts until one is added.

## 9. Sample files (`docs/samples/`)

| File | Contents |
|---|---|
| `offers_baseline.json`, `hotels_baseline.json`, `campaigns_baseline.json` | `/result` of a first run: `baseline: true`, records only |
| `offers_comparison.json`, `hotels_comparison.json`, `campaigns_comparison.json` | `/result` of a second run: records, changes, report, state `pending_review` |
| `failed_runs.json` | One failed run for each kind of failure |
| `create_flow.json` | The task, plan, run and execute responses, one feedback response, and one item of the run list |

Between them the comparison files contain every `kind` in section 6.

**Connecting the backend.** The backend's CORS setting (`CORS_ORIGINS` in its environment) must list the address the
frontend is served from. A browser-based frontend (for example Next.js) needs this. A server-side one (for example
Streamlit) does not.
