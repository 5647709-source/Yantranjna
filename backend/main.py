from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Yantrajna Proof-of-Work API")


class Candidate(BaseModel):
    name: str
    email: str
    college: str


@app.get("/health")
def health_check():
    return {"status": "ok", "project": "Yantrajna"}


@app.post("/candidates")
def create_candidate(candidate: Candidate):
    return {
        "message": "Candidate created!",
        "data": candidate,
    }