# Team Contributions

| Date | Name | What I did |
| 2026-11-05 | Sahil Jadhav | Created repo, folder structure, config template, contributing rules |
| 2026-11-15 | Sandhya Shree G M | Backend setup: Python, venv, FastAPI; built GET /health in backend/main.py; added requirements.txt; pushed first backend commit |
| 2026-11-15 | Sandhya Shree G M | Added SQLite database setup, tasks table, and POST/GET /api/tasks endpoints |
| 2026-11-15 | Sandhya Shree G M | Added plans table and POST /api/plans, POST /api/plans/{id}/approve, GET /api/plans/{id} with task status updates |
| 2026-11-15 | Sandhya Shree G M | Added plans table and POST /api/plans, POST /api/plans/{id}/approve, GET /api/plans/{id} with task status updates; created Supabase project |
| 2026-11-16 | Sandhya Shree G M | Switched database from SQLite to Supabase PostgreSQL (env-based DATABASE_URL, RLS enabled on tasks and plans) |
| 2026-11-16 | Sandhya Shree G M | Added runs table and POST /api/runs, GET /api/runs/{id}, POST /api/runs/{id}/state with job state validation and step log |
| 2026-11-16 | Sandhya Shree G M | Added snapshots, extracted_records, comparisons, feedback and run_logs tables (models only) and enabled RLS in Supabase for the new tables |
| 2026-11-17 | Sandhya Shree G M | Added POST /api/extract with confidence flagging, step log and run_logs entry |
| 2026-11-17 | Sandhya Shree G M | Added POST /api/compare: matches records by entity against the baseline run, classifies new, removed and changed (price, offer, formatting, missing data), saves comparisons |
| 2026-11-17 | Sahil Jadhav | Move engine(workflows) into repo layout, add config, redirect check and offline tests and fixed a bug in snapshot.py for empty file handling |
| 2026-11-17 | Sahil Jadhav | Added API contract and sample data and Added contract fields, adapter and validator |
| 2026-11-18 | Sandhya Shree G M | Loosened the run state moves (extracting to completed, comparing to completed or pending_review) and state changes now write a run_logs row |
| 2026-11-18 | Sandhya Shree G M | Added a summary column to runs (models, schemas, runs.py); the state endpoint can save a summary |
| 2026-11-18 | Sandhya Shree G M | Added GET /api/runs, which returns all runs newest first |
| 2026-11-18 | Sandhya Shree G M | Added POST /api/feedback: saves reviewer decisions (accepted, rejected, corrected) with an optional comparison id and note |
| 2026-11-18 | S Durga Bhavani | Added data/sample_task_templates.json, data/sample_extraction_schema.json, data/sample_watchlists.csv and docs/data_sources_note.md |
| 2026-11-19 | Sahil Jadhav | Added extraction_contract.md |
| 2026-11-19 | Sahil Jadhav | Connected the engine to the backend: POST /api/runs/{id}/execute runs a workflow in the background and saves records, changes and the report; GET /api/runs/{id}/result returns them; added 7 tests and docs/backend_connection.md |
| 2026-11-19 | Sahil Jadhav | Update contract and samples to match the real API |
| 2026-11-19 | Sandhya Shree G M | Added workflow to run output, summary stored with any final state, GET /api/runs/{id}/result |
| 2026-11-19 | Sandhya Shree G M | Added GET /api/stats: runs per state, runs per failure reason, share of records needing review, feedback count per decision |
| 2026-11-19 | Kareena | Built the Streamlit frontend interfaces for task intake, plan review, run monitoring, human review, and the operations dashboard |
| 2026-11-19 | Sahil Jadhav | Integrated and tested the end-to-end workflow: task intake, plan review and approval, browser run execution, extraction and snapshot comparison, human review, operations dashboard, and frontend-backend API integration |

| 2026-11-24 | Yash | Implemented DeepSeek AI layer (structured planning, reasoning loop, and completion summary with Pydantic validation and unit tests) |
| 2026-11-24 | Sandhya Shree G M | Added the llm_calls table that logs every model call (stage, status, error, duration), a helper that calls any AI function and logs it, and POST /api/ai/plan which saves the AI plan and returns a clean 502 with the error type when the AI fails |
| 2026-11-24 | Sandhya Shree G M | Added the llm_calls table and a helper that logs every AI call (stage, status, error, duration); POST /api/ai/plan with clean 502 errors; connected AI reasoning and completion into the run flow (new "reasoning" state, pending_review on AI failure); added the ai_run_results table and GET /api/runs/{id}/ai for the frontend; backend now loads the API key from backend/.env |
| 2026-11-24 | Sandhya Shree G M | Added the llm_calls table that logs every AI call (stage, model, status, error type, duration); a helper that calls any AI function, logs it and never crashes; POST /api/ai/plan (saves the AI plan, returns a clean 502 with the error type when the AI fails); connected AI reasoning and completion into the run flow (comparing, reasoning, completed or pending_review, and pending_review if the AI fails); added the ai_run_results table and GET /api/runs/{id}/ai for the frontend; backend loads the API key from backend/.env. Verified end to end on the local mock site: baseline run on v1 (run 5, completed, no AI), then run on v2 (run 6) which compared, called DeepSeek for reasoning and completion (both logged as success) and ended in pending_review with a grounded summary |
| 2026-11-27 | Sahil Jadhav | Integrated the AI agent modules into the main project, including DeepSeek-based planning and reasoning, Playwright browser automation, AI-driven extraction, action validation, and workflow orchestration; connected the AI pipeline with the existing FastAPI backend, baseline comparison, execution logging, and human review workflows; resolved integration compatibility issues and verified the complete merged project with 138 passing automated tests |
| 2026-11-30 | Sahil Jadhav | Enhanced AI-driven browser navigation and workflow execution for Offers, Hotels, and Campaigns; integrated authentication detection, saved browser sessions, human login intervention, and resume support; updated frontend run monitoring and API integration; improved mock websites with login/signup and realistic browser interaction scenarios; tested automatic authentication reuse and first-time-user login detection. |