import json

from agents import config


def snapshot_path(workflow):
    return config.snapshot_dir() / f"{workflow}_latest.json"


def load_snapshot(workflow="offers"):
    """Return the records saved by the last run of this workflow, or None if there was none."""
    path = snapshot_path(workflow)
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        print(f"Warning: {path} is empty or damaged, so treating this as the first run.")
        return None


def save_snapshot(records, workflow="offers"):
    """Write the records to this workflow's snapshot file, replacing the old one."""
    path = snapshot_path(workflow)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
