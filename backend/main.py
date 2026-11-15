from fastapi import FastAPI

app = FastAPI(title="MakeMyTrip Web Ops Agent API")

@app.get("/health")
def health_check():
    return {"status": "ok"}