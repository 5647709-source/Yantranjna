from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException
from sqlmodel import Session, select
import json
from services.github import fetch_github_summary
from services.rules import evaluate_evidence
from database import create_db_and_tables, get_session
from models import Candidate, Consent, Evidence
from datetime import datetime, timezone
from pydantic import BaseModel
from models import ProofCard
from services.signing import get_public_key_pem, sign_payload, verify_signature
from typing import Literal
from fastapi import File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from models import HumanReview
from services.resume import extract_resume_skills


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(title="Yantrajna Proof-of-Work API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # during hackathon dev; restrict to frontend URL in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"status": "ok", "project": "Yantrajna"}


# --- Candidates ---
@app.post("/candidates", response_model=Candidate)
def create_candidate(candidate: Candidate, session: Session = Depends(get_session)):
    existing = session.exec(
        select(Candidate).where(Candidate.email == candidate.email)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    session.add(candidate)
    session.commit()
    session.refresh(candidate)
    return candidate


@app.get("/candidates", response_model=list[Candidate])
def list_candidates(session: Session = Depends(get_session)):
    return session.exec(select(Candidate)).all()


@app.get("/candidates/{candidate_id}", response_model=Candidate)
def get_candidate(candidate_id: int, session: Session = Depends(get_session)):
    candidate = session.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return candidate


# --- Privacy Consent ---
@app.post("/candidates/{candidate_id}/consent", response_model=Consent)
def save_consent(
    candidate_id: int,
    consent: Consent,
    session: Session = Depends(get_session),
):
    if not session.get(Candidate, candidate_id):
        raise HTTPException(status_code=404, detail="Candidate not found")

    consent.candidate_id = candidate_id
    session.add(consent)
    session.commit()
    session.refresh(consent)
    return consent


# --- Evidence (Rings / GitHub / Résumé / Cert) ---
@app.post("/candidates/{candidate_id}/evidence", response_model=Evidence)
def add_evidence(
    candidate_id: int,
    evidence: Evidence,
    session: Session = Depends(get_session),
):
    if not session.get(Candidate, candidate_id):
        raise HTTPException(status_code=404, detail="Candidate not found")

    evidence.candidate_id = candidate_id
    session.add(evidence)
    session.commit()
    session.refresh(evidence)
    return evidence


@app.get("/candidates/{candidate_id}/evidence", response_model=list[Evidence])
def list_evidence(candidate_id: int, session: Session = Depends(get_session)):
    return session.exec(
        select(Evidence).where(Evidence.candidate_id == candidate_id)
    ).all()

# --- Fetch real GitHub evidence ---
@app.post("/candidates/{candidate_id}/github", response_model=Evidence)
def sync_github(candidate_id: int, session: Session = Depends(get_session)):
    candidate = session.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    if not candidate.github_username:
        raise HTTPException(status_code=400, detail="Candidate has no github_username")

    try:
        summary = fetch_github_summary(candidate.github_username)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")

    evidence = Evidence(
        candidate_id=candidate_id,
        source="github",
        summary=json.dumps(summary),
    )
    session.add(evidence)
    session.commit()
    session.refresh(evidence)
    return evidence


# --- Run Verification & Fraud Detection ---
@app.post("/candidates/{candidate_id}/verify")
def verify_candidate(candidate_id: int, session: Session = Depends(get_session)):
    candidate = session.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    evidence_list = session.exec(
        select(Evidence).where(Evidence.candidate_id == candidate_id)
    ).all()
    if not evidence_list:
        raise HTTPException(status_code=400, detail="No evidence found for this candidate")

    result = evaluate_evidence(evidence_list)
    return {
        "candidate_id": candidate_id,
        "name": candidate.name,
        **result,
    }

class TamperCheckRequest(BaseModel):
    payload: dict
    signature: str


# --- Generate Signed, Privacy-Filtered Proof Card ---
@app.post("/candidates/{candidate_id}/proof")
def create_proof_card(candidate_id: int, session: Session = Depends(get_session)):
    candidate = session.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    evidence_list = session.exec(
        select(Evidence).where(Evidence.candidate_id == candidate_id)
    ).all()
    if not evidence_list:
        raise HTTPException(status_code=400, detail="No evidence found for this candidate")

    # Get latest consent row (default: hide personal details until consented)
    consent = session.exec(
        select(Consent)
        .where(Consent.candidate_id == candidate_id)
        .order_by(Consent.id.desc())
    ).first()

    share_name = consent.share_name if consent else False
    share_college = consent.share_college if consent else False
    allowed_skills = (
        {s.strip().lower() for s in consent.shared_skills.split(",") if s.strip()}
        if consent
        else set()
    )

    verification = evaluate_evidence(evidence_list)

    # Selective Disclosure: only include fields & skills the candidate agreed to share
    disclosed_skills = [
        s for s in verification["skills"] if s["skill"] in allowed_skills
    ]
    payload = {
        "candidate_id": candidate_id,
        "name": candidate.name if share_name else "REDACTED (private)",
        "college": candidate.college if share_college else "REDACTED (private)",
        "overall_status": verification["overall_status"],
        "skills": disclosed_skills,
        "fraud_flags": verification["fraud_flags"],
        "issued_at": datetime.now(timezone.utc).isoformat(),
    }

    signed = sign_payload(payload)
    card = ProofCard(
        candidate_id=candidate_id,
        overall_status=verification["overall_status"],
        payload_json=signed["payload_json"],
        data_hash=signed["data_hash"],
        signature=signed["signature"],
    )
    session.add(card)
    session.commit()
    session.refresh(card)

    return {
        "proof_id": card.id,
        "payload": payload,
        "data_hash": card.data_hash,
        "signature": card.signature,
    }


# --- Employer: Verify a Stored Proof Card ---
@app.get("/verify/{proof_id}")
def verify_proof_card(proof_id: int, session: Session = Depends(get_session)):
    card = session.get(ProofCard, proof_id)
    if not card:
        raise HTTPException(status_code=404, detail="Proof card not found")

    payload = json.loads(card.payload_json)
    check = verify_signature(payload, card.signature)
    hash_matches = check["computed_hash"] == card.data_hash

    return {
        "proof_id": card.id,
        "valid": check["valid"] and hash_matches,
        "tampered": check["tampered"] or not hash_matches,
        "payload": payload,
        "data_hash": card.data_hash,
        "signature": card.signature,
        "public_key_pem": get_public_key_pem(),
    }


# --- Demo: Test Tamper Detection Manually ---
@app.post("/verify/check")
def check_tamper(request: TamperCheckRequest):
    return verify_signature(request.payload, request.signature)


# --- Employer: Skill-Based Candidate Search ---
@app.get("/employers/search")
def search_by_skill(skill: str, session: Session = Depends(get_session)):
    target = skill.strip().lower()
    cards = session.exec(select(ProofCard)).all()

    matches = []
    for card in cards:
        payload = json.loads(card.payload_json)
        for s in payload.get("skills", []):
            if s["skill"] == target and s["status"] == "Verified":
                matches.append({
                    "proof_id": card.id,
                    "name": payload["name"],
                    "college": payload["college"],
                    "skill": s["skill"],
                    "status": s["status"],
                })
    return {"skill": target, "count": len(matches), "matches": matches}

class ReviewDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = ""


# --- Upload Résumé PDF & Extract Skills ---
@app.post("/candidates/{candidate_id}/resume", response_model=Evidence)
async def upload_resume(
    candidate_id: int,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
):
    if not session.get(Candidate, candidate_id):
        raise HTTPException(status_code=404, detail="Candidate not found")
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")

    pdf_bytes = await file.read()
    try:
        extracted = extract_resume_skills(pdf_bytes)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read PDF: {e}")

    evidence = Evidence(
        candidate_id=candidate_id,
        source="resume",
        summary=json.dumps(extracted),
    )
    session.add(evidence)
    session.commit()
    session.refresh(evidence)
    return evidence


# --- Human-in-the-Loop Review Queue ---
@app.post("/reviews/queue/{candidate_id}")
def queue_for_review(candidate_id: int, session: Session = Depends(get_session)):
    if not session.get(Candidate, candidate_id):
        raise HTTPException(status_code=404, detail="Candidate not found")

    evidence_list = session.exec(
        select(Evidence).where(Evidence.candidate_id == candidate_id)
    ).all()
    if not evidence_list:
        raise HTTPException(status_code=400, detail="No evidence found")

    result = evaluate_evidence(evidence_list)
    if not result["needs_human_review"]:
        return {"message": "No human review needed", "status": result["overall_status"]}

    existing = session.exec(
        select(HumanReview)
        .where(HumanReview.candidate_id == candidate_id, HumanReview.status == "pending")
    ).first()
    if existing:
        return {"message": "Already queued", "review_id": existing.id}

    review = HumanReview(
        candidate_id=candidate_id,
        status="pending",
        flags_json=json.dumps(result["fraud_flags"]),
    )
    session.add(review)
    session.commit()
    session.refresh(review)
    return {"review_id": review.id, "candidate_id": candidate_id, "flags": result["fraud_flags"]}


@app.get("/reviews/pending")
def list_pending_reviews(session: Session = Depends(get_session)):
    reviews = session.exec(
        select(HumanReview).where(HumanReview.status == "pending")
    ).all()
    return [
        {
            "review_id": r.id,
            "candidate_id": r.candidate_id,
            "status": r.status,
            "flags": json.loads(r.flags_json),
        }
        for r in reviews
    ]


@app.post("/reviews/{review_id}/decide")
def decide_review(
    review_id: int,
    body: ReviewDecision,
    session: Session = Depends(get_session),
):
    review = session.get(HumanReview, review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    review.status = body.decision
    review.reviewer_note = body.note
    session.add(review)
    session.commit()
    session.refresh(review)
    return {
        "review_id": review.id,
        "candidate_id": review.candidate_id,
        "status": review.status,
        "reviewer_note": review.reviewer_note,
    }