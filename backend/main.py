import os

from pathlib import Path


def _load_backend_env():
    """Loads backend/.env into the environment (so DEEPSEEK_API_KEY is found).
    Values already set in the system environment are NOT overwritten."""
    env_file = Path(__file__).resolve().parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


_load_backend_env()  # must run BEFORE the imports below

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database.db import Base, engine
from database import models  # noqa: F401  (loads the tables so Base knows about them)
from database import ai_models  # noqa: F401
from api.tasks import router as tasks_router
from api.plans import router as plans_router
from api.runs import router as runs_router
from api.extract import router as extract_router
from api.compare import router as compare_router
from api.baseline import router as baseline_router
from api.feedback import router as feedback_router
from api.engine import router as engine_router  
from api.result import router as result_router
from api.stats import router as stats_router
from api.ai_plan import router as ai_plan_router
from api.ai_result import router as ai_result_router

# Create the tables in the database if they don't exist yet
Base.metadata.create_all(bind=engine)

app = FastAPI(title="MakeMyTrip Web Ops Agent API")

# CORS: allow the frontend to call this API.
# Add more origins later with: CORS_ORIGINS=http://localhost:3000,https://her-app.vercel.app
origins = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks_router)
app.include_router(plans_router)
app.include_router(runs_router)
app.include_router(extract_router)
app.include_router(compare_router)
app.include_router(baseline_router)
app.include_router(feedback_router)
app.include_router(engine_router) 
app.include_router(result_router)
app.include_router(stats_router)
app.include_router(ai_plan_router)
app.include_router(ai_result_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}