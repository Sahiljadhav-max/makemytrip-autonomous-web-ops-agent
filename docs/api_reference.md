# API Reference

Base URL (local): `http://127.0.0.1:8000`
Interactive docs (all endpoints, try them live): `http://127.0.0.1:8000/docs`

This file documents the AI integration endpoints and the run states. For the other
endpoints (tasks, plans, runs, extract, compare, baseline, feedback, result, stats),
see the interactive docs above.

---

## Run states

A run moves through these states. `update_state` rejects any move that is not listed.

| From | Allowed next states |
|---|---|
| running | extracting, failed |
| extracting | comparing, completed, failed, pending_review |
| comparing | reasoning, completed, failed, pending_review |
| reasoning | completed, failed, pending_review |
| pending_review | completed, failed |
| completed | (final) |
| failed | (final) |

Normal flow with AI: `running -> extracting -> comparing -> reasoning -> completed`
(or `pending_review` when the AI asks for human review or an AI step fails).

First run of a workflow only saves a baseline and goes to `completed` without calling the AI.
From the second run onward, the AI reasoning and completion steps run.

---

## POST /api/ai/plan

Generates an AI plan for a task and saves it.

Request body (JSON):

| Field | Type | Notes |
|---|---|---|
| task_id | integer | Required. The task the plan belongs to. |
| objective | string | Required. What the agent should do. |
| target_domains | list of strings | Required. Allowed domains. |
| expected_fields | list of strings | Optional. Fields to extract. |

Example:

```json
{
  "task_id": 5,
  "objective": "Track hotel price changes for Goa",
  "target_domains": ["localhost"],
  "expected_fields": ["price", "hotel_name"]
}
```

Responses:

- `201` The saved plan: `plan_id`, `task_id`, `objective_summary`, `steps` (each with `workflow` and `url`), `extraction_schema`, `requires_approval`, `approved`, `risk_warnings`. If the objective is outside the allowed domains, the AI returns a blocked placeholder plan with `requires_approval: true` and the reasons in `risk_warnings`.
- `422` A required field is missing (the response names the field).
- `502` The AI call failed. Body:

```json
{
  "detail": {
    "error_type": "ai_model_error",
    "detail": "Failed after 3 attempts (HTTP 402: Insufficient Balance ...)"
  }
}
```

Every call, successful or not, is logged in the `llm_calls` table.

---

## GET /api/runs/{run_id}/ai

Returns everything the AI did for one run. Built for the frontend to show AI stages,
reasoning, the final summary and AI errors.

Response (`200`):

```json
{
  "run_id": 12,
  "ai_available": true,
  "reasoning": { "...": "AI reasoning object" },
  "completion": { "...": "AI completion object" },
  "report_text": "Final summary text",
  "final_status": "completed",
  "calls": [
    {
      "stage": "reasoning",
      "model": "deepseek-chat",
      "status": "success",
      "error_type": "",
      "error_detail": "",
      "duration_ms": 2300,
      "created_at": "2026-11-24T10:30:00"
    }
  ]
}
```

| Field | Meaning |
|---|---|
| ai_available | `false` when no AI result is saved for the run (for example baseline runs or old runs). |
| reasoning / completion | The saved AI objects, or `null` if not available. |
| report_text | The final AI summary (also stored in the run's `summary`). |
| final_status | `completed` or `pending_review`. |
| calls | One entry per AI call (stage is `plan`, `reasoning` or `completion`; status is `success` or `failed`). |

Errors: `404` if the run does not exist.

---

## AI failure handling

AI failures never crash a run. They become visible states:

| Where it fails | What happens |
|---|---|
| Plan (`POST /api/ai/plan`) | Returns `502` with `error_type` and `detail`. |
| Reasoning step | Run moves to `pending_review`, the engine's own report is kept as the summary. |
| Completion step | Run moves to `pending_review`, the saved reasoning is kept, the engine's report is the summary. |
| Unexpected error in the run | Run moves to `failed` with `unexpected_error: ...`. |

Error types seen in `llm_calls.error_type`:

| error_type | Meaning |
|---|---|
| missing_api_key | `DEEPSEEK_API_KEY` is not set. |
| ai_model_error | The DeepSeek call failed after retries (for example 401 invalid key, 402 no balance). |
| ai_unexpected_error | The AI function crashed unexpectedly. |

---

## Configuration

Set these in `backend/.env` (this file is gitignored and never committed):

| Variable | Purpose |
|---|---|
| DATABASE_URL | Database connection. |
| DEEPSEEK_API_KEY | DeepSeek API key (server-side only). |
| DEEPSEEK_MODEL | Model name, currently `deepseek-chat`. |

The backend loads `backend/.env` at startup. Restart the server after changing it.