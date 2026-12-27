from typing import Optional
from sqlmodel import SQLModel, Field


class Candidate(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: str = Field(index=True, unique=True)
    college: str
    github_username: Optional[str] = None


class Consent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: int = Field(foreign_key="candidate.id", index=True)
    share_name: bool = True
    share_college: bool = True
    shared_skills: str = ""  # comma-separated, e.g. "python,fastapi"


class Evidence(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: int = Field(foreign_key="candidate.id", index=True)
    source: str  # "rings", "github", "resume", or "cert"
    summary: str  # short description or raw JSON text

class ProofCard(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: int = Field(foreign_key="candidate.id", index=True)
    overall_status: str
    payload_json: str
    data_hash: str
    signature: str

class HumanReview(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: int = Field(foreign_key="candidate.id", index=True)
    status: str = "pending"  # "pending", "approved", or "rejected"
    flags_json: str = "[]"
    reviewer_note: str = ""