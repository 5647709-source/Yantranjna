import asyncio
import hashlib
import json
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.assessment_agent import run_assessment_agent
from app.agents.certificate_agent import (
    finalize_certificate_verification,
    run_certificate_agent,
)
from app.agents.github_agent import fetch_repo_data, run_github_agent
from app.agents.resume_agent import run_resume_agent
from app.agents.scoring_agent import run_scoring_agent
from app.database import get_db, init_db
from app.models import (
    AssessmentSession,
    CandidateConsent,
    CandidateRecord,
    HumanReview,
    ProofCard,
    QuarantinedSubmission,
)
from app.security.sentinel import sentinel_runnable
from app.security.signing import get_public_key_pem, sign_payload, verify_signature


class SubmitAssessmentRequest(BaseModel):
    session_id: str
    user_answers: Dict[str, str] = Field(default_factory=dict)


class ConsentRequest(BaseModel):
    share_name: bool = False
    share_college: bool = False
    college: Optional[str] = None
    shared_skills: List[str] = Field(default_factory=list)


class TamperCheckRequest(BaseModel):
    payload: dict
    signature: str


class ReviewFlagRequest(BaseModel):
    flags: List[str] = Field(default_factory=list)


class ReviewDecisionRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    note: str = ""


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def _parse_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(title="VERITY MVP Backend", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _file_reference(filename: Optional[str], content: bytes, fallback: str) -> str:
    safe_name = os.path.basename(filename or fallback)
    digest = hashlib.sha256(content).hexdigest()[:12]
    return f"{safe_name}#{digest}"


def _serialize_candidate(record: CandidateRecord) -> dict:
    return {
        "id": record.id,
        "session_id": record.session_id,
        "candidate_name": record.candidate_name,
        "resume_reference": record.resume_reference,
        "skill_scores": record.skill_scores,
        "one_line_description": record.one_line_description,
        "limitations": record.limitations,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@app.get("/")
def root() -> dict:
    return {
        "project": "Yantrajna — VERITY Proof-of-Work API",
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze_submission(
    resume: UploadFile = File(...),
    certificate: UploadFile = File(...),
    github_owner: str = Form(...),
    github_repo: str = Form(...),
    github_token: Optional[str] = Form(None),
    db: Session = Depends(get_db),
) -> dict:
    resume_bytes = await resume.read()
    cert_bytes = await certificate.read()

    # Fetch GitHub repository data first so Sentinel can scan the README before any LLM call.
    repo_data = await asyncio.to_thread(
        fetch_repo_data, github_owner, github_repo, github_token
    )

    sentinel_res = sentinel_runnable.invoke(
        {
            "files": [
                {
                    "label": "resume",
                    "filename": resume.filename or "resume.pdf",
                    "file_bytes": resume_bytes,
                },
                {
                    "label": "certificate",
                    "filename": certificate.filename or "certificate.pdf",
                    "file_bytes": cert_bytes,
                },
            ],
            "texts": {
                "github_readme": repo_data.get("readme_full", repo_data.get("readme", ""))
            },
        }
    )

    if sentinel_res.status == "QUARANTINE":
        quarantined = QuarantinedSubmission(
            resume_filename=os.path.basename(resume.filename or "resume.pdf"),
            certificate_filename=os.path.basename(certificate.filename or "certificate.pdf"),
            github_owner=github_owner,
            github_repo=github_repo,
            reasons=sentinel_res.reasons,
            metadata_json={
                "resume_size_bytes": len(resume_bytes),
                "certificate_size_bytes": len(cert_bytes),
                "github_fetch_errors": repo_data.get("fetch_errors", []),
            },
            status="PENDING_REVIEW",
        )
        db.add(quarantined)
        db.commit()
        db.refresh(quarantined)
        return {
            "status": "QUARANTINE",
            "quarantine_id": quarantined.id,
            "reasons": sentinel_res.reasons,
        }

    resume_text = sentinel_res.sanitized_texts.get("resume", "")
    cert_text = sentinel_res.sanitized_texts.get("certificate", "")

    # Run Agents 1, 2, and 3 concurrently; Agent 3 analyzes the repo independently.
    resume_result, cert_raw, github_result = await asyncio.gather(
        asyncio.to_thread(run_resume_agent, resume_text),
        asyncio.to_thread(run_certificate_agent, cert_text, cert_bytes),
        asyncio.to_thread(run_github_agent, repo_data),
    )

    resume_dict = (
        resume_result.model_dump()
        if hasattr(resume_result, "model_dump")
        else dict(resume_result)
    )
    github_dict = (
        github_result.model_dump()
        if hasattr(github_result, "model_dump")
        else dict(github_result)
    )
    cert_dict = finalize_certificate_verification(
        cert_raw, resume_dict.get("candidate_name", "")
    )

    assessment = await asyncio.to_thread(
        run_assessment_agent, resume_dict, cert_dict, github_dict
    )

    session_id = str(uuid.uuid4())
    session_row = AssessmentSession(
        id=session_id,
        resume_reference=_file_reference(resume.filename, resume_bytes, "resume.pdf"),
        certificate_reference=_file_reference(
            certificate.filename, cert_bytes, "certificate.pdf"
        ),
        github_owner=github_owner,
        github_repo=github_repo,
        resume_analysis=resume_dict,
        certificate_analysis=cert_dict,
        github_analysis=github_dict,
        public_questions=assessment["public_questions"],
        answer_key=assessment["answer_key"],
    )
    db.add(session_row)
    db.commit()

    return {
        "status": "CLEAN",
        "session_id": session_id,
        "public_questions": assessment["public_questions"],
        "findings": {
            "resume": resume_dict,
            "certificate": cert_dict,
            "github": github_dict,
        },
    }


@app.post("/api/submit-assessment")
async def submit_assessment(
    payload: SubmitAssessmentRequest,
    db: Session = Depends(get_db),
) -> dict:
    session_row = (
        db.query(AssessmentSession)
        .filter(AssessmentSession.id == payload.session_id)
        .first()
    )
    if not session_row:
        raise HTTPException(status_code=404, detail="Assessment session not found")

    scoring_result = await asyncio.to_thread(
        run_scoring_agent,
        session_row.resume_analysis,
        session_row.certificate_analysis,
        session_row.github_analysis,
        session_row.answer_key,
        payload.user_answers,
    )

    record = CandidateRecord(
        session_id=session_row.id,
        candidate_name=scoring_result["candidate_name"],
        resume_reference=session_row.resume_reference,
        skill_scores=scoring_result["skill_scores"],
        one_line_description=scoring_result["one_line_description"],
        limitations=scoring_result["limitations"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return _serialize_candidate(record)


@app.get("/api/candidates")
def list_candidates(db: Session = Depends(get_db)) -> list[dict]:
    records = db.query(CandidateRecord).order_by(CandidateRecord.id.desc()).all()
    return [_serialize_candidate(record) for record in records]


@app.get("/api/candidates/{candidate_id}")
def get_candidate(candidate_id: int, db: Session = Depends(get_db)) -> dict:
    record = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return _serialize_candidate(record)


def _skill_status(score: int) -> str:
    if score >= 70:
        return "VERIFIED"
    if score >= 40:
        return "SUPPORTED"
    return "UNVERIFIED"


def _compute_overall_status(
    skill_scores: Dict[str, int],
    red_flags: List[str],
    latest_review: Optional[HumanReview],
) -> str:
    if latest_review:
        if latest_review.status == "REJECTED":
            return "FLAGGED"
        if latest_review.status == "PENDING_REVIEW":
            return "NEEDS_REVIEW"
    if red_flags and not (latest_review and latest_review.status == "APPROVED"):
        return "NEEDS_REVIEW"
    if not skill_scores:
        return "UNVERIFIED"
    if any(score >= 70 for score in skill_scores.values()):
        return "VERIFIED"
    if any(score >= 40 for score in skill_scores.values()):
        return "SUPPORTED"
    return "UNVERIFIED"


# --- Privacy-First Selective Disclosure (Consent) ---
@app.get("/api/candidates/{candidate_id}/consent")
def get_consent(candidate_id: int, db: Session = Depends(get_db)) -> dict:
    record = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Candidate not found")

    consent = (
        db.query(CandidateConsent)
        .filter(CandidateConsent.candidate_id == candidate_id)
        .first()
    )
    if not consent:
        return {
            "candidate_id": candidate_id,
            "share_name": False,
            "share_college": False,
            "college": None,
            "shared_skills": [],
            "updated_at": None,
        }
    return {
        "candidate_id": consent.candidate_id,
        "share_name": consent.share_name,
        "share_college": consent.share_college,
        "college": consent.college,
        "shared_skills": consent.shared_skills,
        "updated_at": consent.updated_at.isoformat() if consent.updated_at else None,
    }


@app.put("/api/candidates/{candidate_id}/consent")
def save_consent(
    candidate_id: int,
    payload: ConsentRequest,
    db: Session = Depends(get_db),
) -> dict:
    record = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Candidate not found")

    deduped_skills: Dict[str, str] = {}
    for s in payload.shared_skills:
        cleaned = s.strip()
        if cleaned and cleaned.lower() not in deduped_skills:
            deduped_skills[cleaned.lower()] = cleaned
    cleaned_skills = sorted(deduped_skills.values(), key=str.lower)
    consent = (
        db.query(CandidateConsent)
        .filter(CandidateConsent.candidate_id == candidate_id)
        .first()
    )
    if consent:
        consent.share_name = payload.share_name
        consent.share_college = payload.share_college
        consent.college = payload.college.strip() if payload.college else None
        consent.shared_skills = cleaned_skills
        consent.updated_at = datetime.now(timezone.utc)
    else:
        consent = CandidateConsent(
            candidate_id=candidate_id,
            share_name=payload.share_name,
            share_college=payload.share_college,
            college=payload.college.strip() if payload.college else None,
            shared_skills=cleaned_skills,
        )
        db.add(consent)

    db.commit()
    db.refresh(consent)
    return {
        "candidate_id": consent.candidate_id,
        "share_name": consent.share_name,
        "share_college": consent.share_college,
        "college": consent.college,
        "shared_skills": consent.shared_skills,
        "updated_at": consent.updated_at.isoformat() if consent.updated_at else None,
    }


# --- Signed Proof Card & Tamper Detection (Ed25519 + SHA-256) ---
@app.post("/api/candidates/{candidate_id}/proof")
def create_proof_card(candidate_id: int, db: Session = Depends(get_db)) -> dict:
    record = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Candidate not found")

    session_row = (
        db.query(AssessmentSession)
        .filter(AssessmentSession.id == record.session_id)
        .first()
    )
    red_flags = (
        list((session_row.github_analysis or {}).get("red_flags", []))
        if session_row
        else []
    )
    consent = (
        db.query(CandidateConsent)
        .filter(CandidateConsent.candidate_id == candidate_id)
        .first()
    )
    latest_review = (
        db.query(HumanReview)
        .filter(HumanReview.candidate_id == candidate_id)
        .order_by(HumanReview.id.desc())
        .first()
    )

    share_name = bool(consent.share_name) if consent else False
    share_college = bool(consent.share_college) if consent else False
    college_value = consent.college if (consent and consent.college) else "Not provided"
    allowed_skills = (
        {s.strip().lower() for s in consent.shared_skills if s.strip()}
        if consent
        else set()
    )

    disclosed_skills = [
        {
            "skill": skill,
            "score": int(score),
            "status": _skill_status(int(score)),
        }
        for skill, score in (record.skill_scores or {}).items()
        if skill.strip().lower() in allowed_skills
    ]

    overall_status = _compute_overall_status(
        record.skill_scores or {}, red_flags, latest_review
    )
    proof_id = str(uuid.uuid4())
    payload = {
        "proof_id": proof_id,
        "candidate_id": candidate_id,
        "name": record.candidate_name if share_name else "REDACTED (private)",
        "college": college_value if share_college else "REDACTED (private)",
        "overall_status": overall_status,
        "skills": disclosed_skills,
        "summary": record.one_line_description,
        "limitations": record.limitations,
        "red_flags": red_flags,
        "resume_reference": record.resume_reference,
        "issued_at": datetime.now(timezone.utc).isoformat(),
    }

    signed = sign_payload(payload)
    card = ProofCard(
        id=proof_id,
        candidate_id=candidate_id,
        overall_status=overall_status,
        payload_json=signed["payload_json"],
        data_hash=signed["data_hash"],
        signature=signed["signature"],
    )
    db.add(card)
    db.commit()
    db.refresh(card)

    return {
        "proof_id": card.id,
        "payload": payload,
        "data_hash": card.data_hash,
        "signature": card.signature,
        "public_key_pem": get_public_key_pem(),
    }


@app.get("/api/proofs")
def list_proof_cards(db: Session = Depends(get_db)) -> list[dict]:
    cards = db.query(ProofCard).order_by(ProofCard.created_at.desc()).all()
    results = []
    for card in cards:
        payload = json.loads(card.payload_json)
        results.append(
            {
                "proof_id": card.id,
                "candidate_id": card.candidate_id,
                "name": payload.get("name", "REDACTED (private)"),
                "college": payload.get("college", "REDACTED (private)"),
                "overall_status": card.overall_status,
                "skills_count": len(payload.get("skills", [])),
                "issued_at": payload.get("issued_at"),
            }
        )
    return results


@app.post("/api/proofs/verify")
def verify_proof_tamper_check(request: TamperCheckRequest) -> dict:
    check = verify_signature(request.payload, request.signature)
    return {
        **check,
        "public_key_pem": get_public_key_pem(),
    }


@app.get("/api/proofs/{proof_id}")
def get_and_verify_proof_card(proof_id: str, db: Session = Depends(get_db)) -> dict:
    card = db.query(ProofCard).filter(ProofCard.id == proof_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Proof card not found")

    payload = json.loads(card.payload_json)
    check = verify_signature(payload, card.signature)
    hash_matches = check["computed_hash"] == card.data_hash
    valid = check["valid"] and hash_matches

    return {
        "proof_id": card.id,
        "valid": valid,
        "tampered": not valid,
        "payload": payload,
        "data_hash": card.data_hash,
        "signature": card.signature,
        "public_key_pem": get_public_key_pem(),
    }


# --- Employer Skill-Based Search (Consented & Verified Proof Cards Only) ---
@app.get("/api/employers/search")
def search_candidates_by_skill(
    skill: str,
    min_score: int = 0,
    db: Session = Depends(get_db),
) -> dict:
    target = skill.strip().lower()
    if not target:
        raise HTTPException(status_code=400, detail="Skill query cannot be empty")

    cards = db.query(ProofCard).order_by(ProofCard.created_at.desc()).all()
    matches = []
    for card in cards:
        payload = json.loads(card.payload_json)
        check = verify_signature(payload, card.signature)
        if not (check["valid"] and check["computed_hash"] == card.data_hash):
            continue

        for entry in payload.get("skills", []):
            if (
                entry.get("skill", "").strip().lower() == target
                and int(entry.get("score", 0)) >= min_score
                and entry.get("status") in {"VERIFIED", "SUPPORTED"}
            ):
                matches.append(
                    {
                        "proof_id": card.id,
                        "name": payload.get("name"),
                        "college": payload.get("college"),
                        "skill": entry.get("skill"),
                        "score": entry.get("score"),
                        "skill_status": entry.get("status"),
                        "overall_status": payload.get("overall_status"),
                        "issued_at": payload.get("issued_at"),
                    }
                )
    return {"skill": target, "count": len(matches), "matches": matches}


# --- Human-in-the-Loop Review Queue ---
@app.get("/api/reviews/pending")
def list_pending_reviews(db: Session = Depends(get_db)) -> dict:
    quarantined = (
        db.query(QuarantinedSubmission)
        .filter(QuarantinedSubmission.status == "PENDING_REVIEW")
        .order_by(QuarantinedSubmission.id.desc())
        .all()
    )
    flagged_candidates = (
        db.query(HumanReview)
        .filter(HumanReview.status == "PENDING_REVIEW")
        .order_by(HumanReview.id.desc())
        .all()
    )
    return {
        "quarantined_submissions": [
            {
                "quarantine_id": q.id,
                "resume_filename": q.resume_filename,
                "certificate_filename": q.certificate_filename,
                "github_owner": q.github_owner,
                "github_repo": q.github_repo,
                "reasons": q.reasons,
                "status": q.status,
                "created_at": q.created_at.isoformat() if q.created_at else None,
            }
            for q in quarantined
        ],
        "candidate_reviews": [
            {
                "review_id": r.id,
                "candidate_id": r.candidate_id,
                "status": r.status,
                "flags": r.flags,
                "reviewer_note": r.reviewer_note,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in flagged_candidates
        ],
    }


@app.post("/api/reviews/quarantine/{quarantine_id}/decide")
def decide_quarantine_review(
    quarantine_id: int,
    body: ReviewDecisionRequest,
    db: Session = Depends(get_db),
) -> dict:
    quarantined = (
        db.query(QuarantinedSubmission)
        .filter(QuarantinedSubmission.id == quarantine_id)
        .first()
    )
    if not quarantined:
        raise HTTPException(status_code=404, detail="Quarantined submission not found")

    quarantined.status = body.decision
    meta = dict(quarantined.metadata_json or {})
    meta["reviewer_note"] = body.note
    meta["decided_at"] = datetime.now(timezone.utc).isoformat()
    quarantined.metadata_json = meta
    db.commit()
    db.refresh(quarantined)

    return {
        "quarantine_id": quarantined.id,
        "status": quarantined.status,
        "reviewer_note": body.note,
    }


@app.post("/api/reviews/candidate/{candidate_id}/flag")
def flag_candidate_for_review(
    candidate_id: int,
    body: ReviewFlagRequest,
    db: Session = Depends(get_db),
) -> dict:
    record = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Candidate not found")

    existing = (
        db.query(HumanReview)
        .filter(
            HumanReview.candidate_id == candidate_id,
            HumanReview.status == "PENDING_REVIEW",
        )
        .first()
    )
    if existing:
        return {
            "review_id": existing.id,
            "candidate_id": existing.candidate_id,
            "status": existing.status,
            "flags": existing.flags,
            "message": "Already queued for review",
        }

    flags = [f.strip() for f in body.flags if f.strip()]
    if not flags:
        session_row = (
            db.query(AssessmentSession)
            .filter(AssessmentSession.id == record.session_id)
            .first()
        )
        if session_row:
            flags = list((session_row.github_analysis or {}).get("red_flags", []))
    if not flags:
        flags = ["Manual review requested"]

    review = HumanReview(
        candidate_id=candidate_id,
        status="PENDING_REVIEW",
        flags=flags,
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    return {
        "review_id": review.id,
        "candidate_id": review.candidate_id,
        "status": review.status,
        "flags": review.flags,
    }


@app.post("/api/reviews/{review_id}/decide")
def decide_candidate_review(
    review_id: int,
    body: ReviewDecisionRequest,
    db: Session = Depends(get_db),
) -> dict:
    review = db.query(HumanReview).filter(HumanReview.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    review.status = body.decision
    review.reviewer_note = body.note
    review.decided_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(review)

    return {
        "review_id": review.id,
        "candidate_id": review.candidate_id,
        "status": review.status,
        "reviewer_note": review.reviewer_note,
        "decided_at": review.decided_at.isoformat() if review.decided_at else None,
    }
