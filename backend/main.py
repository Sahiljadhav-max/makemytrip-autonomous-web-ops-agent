from fastapi import FastAPI

from database.db import Base, engine
from database import models  # noqa: F401  (loads the tables so Base knows about them)
from api.tasks import router as tasks_router
from api.plans import router as plans_router
from api.runs import router as runs_router
from api.extract import router as extract_router
from api.compare import router as compare_router
from api.baseline import router as baseline_router
from api.feedback import router as feedback_router

# Create the tables in the database if they don't exist yet
Base.metadata.create_all(bind=engine)

app = FastAPI(title="MakeMyTrip Web Ops Agent API")
app.include_router(tasks_router)
app.include_router(plans_router)
app.include_router(runs_router)
app.include_router(extract_router)
app.include_router(compare_router)
app.include_router(baseline_router)
app.include_router(feedback_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
