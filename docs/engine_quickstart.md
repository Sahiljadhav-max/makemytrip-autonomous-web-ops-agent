# Engine quickstart (browser + extraction + comparison)

Run everything from the **repo root**.

## One-time setup
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r agents/requirements.txt
playwright install chromium
```
Copy `.env.example` to `.env` if you want to change `ALLOWED_DOMAINS` or `RATE_LIMIT_SECONDS`.

## Run the three workflows
Terminal 1 (serves the saved mock pages):
```powershell
python -m http.server 8000 --directory mock_site
```
Terminal 2:
```powershell
python -m agents.run offers    http://localhost:8000/v1/offers.html     # first run: saves a baseline
python -m agents.run offers    http://localhost:8000/v2/offers.html     # second run: detects changes
python -m agents.run hotels    http://localhost:8000/v1/hotels.html
python -m agents.run hotels    http://localhost:8000/v2/hotels.html
python -m agents.run campaigns http://localhost:8000/v1/campaigns.html
python -m agents.run campaigns http://localhost:8000/v2/campaigns.html
```
To start over, delete the `data/snapshots/` folder.
Outputs (all git-ignored): `evidence/` (screenshot + HTML per run), `logs/runs.jsonl` (audit trail), `reports/` (latest text report), `data/snapshots/` (previous run).

## Run the tests (no browser or server needed)
```powershell
python -m pytest -q
```

## Where things live
| Part | Folder |
|---|---|
| Settings (allowlist, delay, output folders) | `agents/config.py` |
| Safe browser (allowlist, rate limit, redirect check, evidence) | `agents/browser_execution/safe_fetch.py` |
| Engine (states, error handling, audit log) | `agents/run.py`, `agents/runlog.py`, `agents/snapshot.py` |
| Comparison (noise vs real change) | `agents/reasoning_loop/` |
| Report writing | `agents/completion/` |
| One plug-in per workflow | `agents/workflows/` |
| Page readers and cleaning | `extraction/parsers/`, `extraction/normalizers/` |
| Mock competitor site (v1 = yesterday, v2 = today) | `mock_site/` |

## Add a new workflow
Add `extract_x.py` (parser), `compare_x.py`, `summary_x.py`, then a small `agents/workflows/x.py` with `extract`, `compare` and `summarize`. The engine finds it automatically.
