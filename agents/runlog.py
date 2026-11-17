import json
from datetime import datetime

from agents import config


def log(run_id, state, **details):
    """Write one line to the activity log (audit trail) and also print it."""
    path = config.log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"run_id": run_id, "state": state,
           "time": datetime.now().isoformat(timespec="seconds"), **details}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(f"[{run_id}] {state}", details if details else "")
