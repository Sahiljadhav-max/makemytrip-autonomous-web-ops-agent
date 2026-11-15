from fastapi import FastAPI

from database.db import Base, engine
from database import models  # noqa: F401  (loads the tables so Base knows about them)

# Create the tables in the database if they don't exist yet
Base.metadata.create_all(bind=engine)

app = FastAPI(title="MakeMyTrip Web Ops Agent API")


@app.get("/health")
def health_check():
    return {"status": "ok"}