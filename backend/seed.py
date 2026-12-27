import json
from sqlmodel import Session, select

from database import create_db_and_tables, engine
from models import Candidate, Consent, Evidence


PERSONAS = [
    {
        "candidate": {
            "name": "Asha Genuine",
            "email": "asha@demo.local",
            "college": "MITACSC Pune",
            "github_username": "asha-genuine",
        },
        "consent": {"share_name": True, "share_college": True, "shared_skills": "python,fastapi,sql"},
        "evidence": [
            ("rings", {"active_minutes": 180, "idle_ratio": 0.08, "burst_events": 0, "skills": ["python", "fastapi", "sql"]}),
            ("github", {"repo_count": 8, "fork_ratio": 0.12, "max_commits_per_min": 1, "languages": ["python"], "skills": ["fastapi", "sql"]}),
            ("resume", {"skills": ["python", "fastapi", "sql"]}),
        ],
    },
    {
        "candidate": {
            "name": "Rohan Padded",
            "email": "rohan@demo.local",
            "college": "MITACSC Pune",
            "github_username": "rohan-padded",
        },
        "consent": {"share_name": True, "share_college": False, "shared_skills": "python,react"},
        "evidence": [
            ("rings", {"active_minutes": 210, "idle_ratio": 0.72, "burst_events": 16, "skills": ["python", "react"]}),
            ("github", {"repo_count": 4, "fork_ratio": 0.25, "max_commits_per_min": 2, "languages": ["python"]}),
            ("resume", {"skills": ["python", "react", "ai"]}),
        ],
    },
    {
        "candidate": {
            "name": "Vikram Fake",
            "email": "vikram@demo.local",
            "college": "MITACSC Pune",
            "github_username": "vikram-fake",
        },
        "consent": {"share_name": False, "share_college": False, "shared_skills": "kubernetes"},
        "evidence": [
            ("rings", {"active_minutes": 6, "idle_ratio": 0.10, "burst_events": 45, "skills": ["kubernetes", "ml"]}),
            ("github", {"repo_count": 10, "fork_ratio": 0.90, "max_commits_per_min": 30, "languages": ["kubernetes"]}),
            ("resume", {"skills": ["kubernetes", "ml", "rust"]}),
        ],
    },
]


def seed():
    create_db_and_tables()
    with Session(engine) as session:
        for p in PERSONAS:
            existing = session.exec(
                select(Candidate).where(Candidate.email == p["candidate"]["email"])
            ).first()
            if existing:
                print(f"Skipping existing persona: {existing.name}")
                continue

            cand = Candidate(**p["candidate"])
            session.add(cand)
            session.commit()
            session.refresh(cand)

            session.add(Consent(candidate_id=cand.id, **p["consent"]))
            for source, payload in p["evidence"]:
                session.add(
                    Evidence(candidate_id=cand.id, source=source, summary=json.dumps(payload))
                )
            session.commit()
            print(f"Added persona: {cand.name} (id={cand.id})")


if __name__ == "__main__":
    seed()