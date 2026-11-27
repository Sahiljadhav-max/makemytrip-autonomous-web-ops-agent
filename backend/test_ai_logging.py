from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.db import Base
from database import models, ai_models  # noqa: F401  (so the tables exist)
from database.ai_models import LlmCall
from services.ai_logging import call_and_log

engine = create_engine("sqlite:///:memory:")
Base.metadata.create_all(engine)
db = sessionmaker(bind=engine)()


def good(**kw):
    return {"ok": True, "plan": {}}


def bad(**kw):
    return {"ok": False, "error_type": "ai_model_error", "detail": "boom"}


def crash(**kw):
    raise RuntimeError("something broke")


r1 = call_and_log(db, "plan", good, objective="x")
r2 = call_and_log(db, "reasoning", bad, run_id=None)
r3 = call_and_log(db, "completion", crash)

assert r1["ok"] is True
assert r2["ok"] is False and r2["error_type"] == "ai_model_error"
assert r3["ok"] is False and r3["error_type"] == "ai_unexpected_error"

rows = db.query(LlmCall).order_by(LlmCall.id).all()
assert [r.status for r in rows] == ["success", "failed", "failed"]
assert [r.stage for r in rows] == ["plan", "reasoning", "completion"]
assert rows[1].error_type == "ai_model_error"
assert rows[2].error_type == "ai_unexpected_error"

print("ALL TESTS PASSED: success, AI failure and crash are all logged correctly")