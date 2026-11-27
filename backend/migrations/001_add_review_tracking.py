"""Migration 001: risk-based human review columns on the comparisons table (PostgreSQL).

Run from the repo root:
    .\\backend\\venv\\Scripts\\python.exe backend\\migrations\\001_add_review_tracking.py
        preview only, changes nothing
    ... the same command with --apply at the end
        makes the change

Safe to run more than once. Adding the columns and updating old rows happen in ONE
transaction, so if anything fails, nothing is changed."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text

BACKEND = Path(__file__).resolve().parents[1]

ADD_COLUMNS = [
    "ALTER TABLE comparisons ADD COLUMN IF NOT EXISTS "
    "review_required BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE comparisons ADD COLUMN IF NOT EXISTS "
    "review_status VARCHAR(50) NOT NULL DEFAULT 'not_required'",
]

# Older findings that should be flagged and belong to a run that has not finished yet
# (same rule as needs_human_review in api/compare.py)
OLD_FLAGGED = """
    (c.change_type = 'missing_data' OR c.confidence < 0.7)
    AND c.run_id IN (SELECT id FROM runs WHERE state NOT IN ('completed', 'failed'))
"""

# A finding that already has feedback keeps the latest decision; the others become pending
BACKFILL = f"""
    UPDATE comparisons AS c
    SET review_required = TRUE,
        review_status = COALESCE(
            (SELECT f.decision FROM feedback f
             WHERE f.comparison_id = c.id ORDER BY f.id DESC LIMIT 1),
            'pending')
    WHERE NOT c.review_required AND {OLD_FLAGGED}
"""


def main():
    apply = "--apply" in sys.argv[1:]
    load_dotenv(BACKEND / ".env")
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set")

    engine = create_engine(url)
    if engine.dialect.name != "postgresql":
        sys.exit(f"Stopped: this migration is for PostgreSQL, but DATABASE_URL is {engine.dialect.name}")
    print(f"Database host: {engine.url.host}")

    with engine.begin() as conn:
        if apply:
            conn.execute(text("SET LOCAL lock_timeout = '5s'"))  # fail instead of waiting forever
        else:
            conn.execute(text("SET TRANSACTION READ ONLY"))

        columns = {c["name"] for c in inspect(conn).get_columns("comparisons")}
        missing = [n for n in ("review_required", "review_status") if n not in columns]
        print(f"Missing columns: {', '.join(missing) or 'none'}")

        if apply:
            for statement in ADD_COLUMNS:
                conn.execute(text(statement))
            updated = conn.execute(text(BACKFILL)).rowcount
        else:
            query = f"SELECT count(*) FROM comparisons AS c WHERE {OLD_FLAGGED}"
            if "review_required" in columns:
                query += " AND NOT c.review_required"
            updated = conn.execute(text(query)).scalar()

    if apply:
        print(f"Migration applied. Older findings marked for review: {updated}")
    else:
        print(f"Older findings that would be marked for review: {updated}")
        print("PREVIEW ONLY, nothing was changed")


if __name__ == "__main__":
    main()