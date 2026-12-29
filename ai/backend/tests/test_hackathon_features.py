import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AssessmentSession,
    CandidateRecord,
    ProofCard,
    QuarantinedSubmission,
)


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SIGNING_KEY_PATH", str(tmp_path / "test_private_key.pem"))

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, TestingSessionLocal
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _seed_candidate(SessionLocal, *, red_flags=None, skill_scores=None):
    with SessionLocal() as db:
        session_row = AssessmentSession(
            id="sess-test-1",
            resume_reference="alex.pdf#abc123",
            certificate_reference="cert.pdf#def456",
            github_owner="alexrivera",
            github_repo="verity-api",
            resume_analysis={"candidate_name": "Alex Rivera", "claimed_skills": ["Python", "AWS"]},
            certificate_analysis={"status": "VERIFIED", "course_name": "AWS"},
            github_analysis={"verified_skills": ["Python"], "red_flags": red_flags or []},
            public_questions=[],
            answer_key={},
        )
        db.add(session_row)
        record = CandidateRecord(
            session_id="sess-test-1",
            candidate_name="Alex Rivera",
            resume_reference="alex.pdf#abc123",
            skill_scores=skill_scores or {"Python": 85, "AWS": 45},
            one_line_description="Demonstrates strong Python and AWS fundamentals.",
            limitations="No production deployment evidence verified.",
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record.id


def test_consent_defaults_to_private_and_updates(api_client):
    client, SessionLocal = api_client
    cid = _seed_candidate(SessionLocal)

    default_resp = client.get(f"/api/candidates/{cid}/consent")
    assert default_resp.status_code == 200
    assert default_resp.json()["share_name"] is False
    assert default_resp.json()["share_college"] is False
    assert default_resp.json()["shared_skills"] == []

    # Without consent, issued proof card must redact PII and withhold skills
    private_card = client.post(f"/api/candidates/{cid}/proof").json()
    assert private_card["payload"]["name"] == "REDACTED (private)"
    assert private_card["payload"]["college"] == "REDACTED (private)"
    assert private_card["payload"]["skills"] == []

    # Save selective disclosure consent
    put_resp = client.put(
        f"/api/candidates/{cid}/consent",
        json={
            "share_name": True,
            "share_college": False,
            "college": "MITACSC Pune",
            "shared_skills": ["Python", "python"],
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["share_name"] is True
    assert put_resp.json()["share_college"] is False
    assert put_resp.json()["shared_skills"] == ["Python"]

    shared_card = client.post(f"/api/candidates/{cid}/proof").json()
    assert shared_card["payload"]["name"] == "Alex Rivera"
    assert shared_card["payload"]["college"] == "REDACTED (private)"
    assert len(shared_card["payload"]["skills"]) == 1
    assert shared_card["payload"]["skills"][0]["skill"] == "Python"
    assert shared_card["payload"]["skills"][0]["status"] == "VERIFIED"


def test_proof_card_signing_and_tamper_detection(api_client):
    client, SessionLocal = api_client
    cid = _seed_candidate(SessionLocal)
    client.put(
        f"/api/candidates/{cid}/consent",
        json={"share_name": True, "share_college": True, "college": "MITACSC", "shared_skills": ["Python"]},
    )

    issued = client.post(f"/api/candidates/{cid}/proof").json()
    proof_id = issued["proof_id"]

    # Fresh fetch verifies cleanly
    verify_ok = client.get(f"/api/proofs/{proof_id}")
    assert verify_ok.status_code == 200
    assert verify_ok.json()["valid"] is True
    assert verify_ok.json()["tampered"] is False

    # Tamper payload score and verify via /api/proofs/verify
    tampered_payload = dict(issued["payload"])
    tampered_payload["overall_status"] = "FAKE_OVERRIDE"
    check_tampered = client.post(
        "/api/proofs/verify",
        json={"payload": tampered_payload, "signature": issued["signature"]},
    )
    assert check_tampered.status_code == 200
    assert check_tampered.json()["valid"] is False
    assert check_tampered.json()["tampered"] is True

    # Tamper directly in database -> GET /api/proofs/{id} catches it
    with SessionLocal() as db:
        card = db.query(ProofCard).filter(ProofCard.id == proof_id).first()
        card.payload_json = card.payload_json.replace("Alex Rivera", "Fake Hacker")
        db.commit()

    verify_db_tampered = client.get(f"/api/proofs/{proof_id}")
    assert verify_db_tampered.json()["valid"] is False
    assert verify_db_tampered.json()["tampered"] is True


def test_employer_search_respects_consent_and_integrity(api_client):
    client, SessionLocal = api_client
    cid = _seed_candidate(SessionLocal)
    client.put(
        f"/api/candidates/{cid}/consent",
        json={"share_name": True, "share_college": False, "shared_skills": ["Python"]},
    )
    client.post(f"/api/candidates/{cid}/proof")

    # Python was consented -> found
    py_resp = client.get("/api/employers/search", params={"skill": "python", "min_score": 70})
    assert py_resp.status_code == 200
    assert py_resp.json()["count"] == 1
    assert py_resp.json()["matches"][0]["name"] == "Alex Rivera"
    assert py_resp.json()["matches"][0]["college"] == "REDACTED (private)"

    # AWS was NOT consented -> hidden from employer search
    aws_resp = client.get("/api/employers/search", params={"skill": "aws"})
    assert aws_resp.status_code == 200
    assert aws_resp.json()["count"] == 0


def test_human_review_queue_for_quarantine_and_flagged_candidate(api_client):
    client, SessionLocal = api_client
    cid = _seed_candidate(SessionLocal, red_flags=["Suspicious commit burst"])

    # Seed a quarantined submission
    with SessionLocal() as db:
        q = QuarantinedSubmission(
            resume_filename="evil.pdf",
            certificate_filename="cert.pdf",
            github_owner="bob",
            github_repo="spam",
            reasons=["Prompt injection detected"],
            status="PENDING_REVIEW",
        )
        db.add(q)
        db.commit()
        db.refresh(q)
        qid = q.id

    # Red flags automatically set proof card to NEEDS_REVIEW
    card_before = client.post(f"/api/candidates/{cid}/proof").json()
    assert card_before["payload"]["overall_status"] == "NEEDS_REVIEW"

    # Flag candidate explicitly
    flag_resp = client.post(f"/api/reviews/candidate/{cid}/flag", json={"flags": ["Suspicious commit burst"]})
    assert flag_resp.status_code == 200
    review_id = flag_resp.json()["review_id"]

    # Both show up in pending queue
    pending = client.get("/api/reviews/pending").json()
    assert len(pending["quarantined_submissions"]) == 1
    assert len(pending["candidate_reviews"]) == 1

    # Approve candidate review -> proof card becomes VERIFIED
    decide_cand = client.post(
        f"/api/reviews/{review_id}/decide",
        json={"decision": "APPROVED", "note": "Verified manually"},
    )
    assert decide_cand.status_code == 200
    assert decide_cand.json()["status"] == "APPROVED"

    card_after = client.post(f"/api/candidates/{cid}/proof").json()
    assert card_after["payload"]["overall_status"] == "VERIFIED"

    # Reject quarantined submission
    decide_q = client.post(
        f"/api/reviews/quarantine/{qid}/decide",
        json={"decision": "REJECTED", "note": "Confirmed prompt injection"},
    )
    assert decide_q.status_code == 200
    assert decide_q.json()["status"] == "REJECTED"

    # Queue is now empty
    pending_after = client.get("/api/reviews/pending").json()
    assert pending_after["quarantined_submissions"] == []
    assert pending_after["candidate_reviews"] == []
