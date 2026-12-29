# Yantranjna — VERITY Proof of Work

Privacy-first proof-of-work platform (Incursion 2027 · RP-4) that turns consented evidence (résumé, certificate, and GitHub work) into tamper-evident, selectively disclosable skill records.

## Repository Structure

```text
Yantranjna/
├── ai/
│   ├── backend/          # Active FastAPI backend (AI agents, security, DB, signing, APIs)
│   │   ├── app/
│   │   │   ├── main.py         # FastAPI endpoints
│   │   │   ├── models.py       # SQLAlchemy models
│   │   │   ├── database.py     # PostgreSQL or SQLite connection
│   │   │   ├── agents/         # Resume, Certificate, GitHub, Assessment, Scoring + fallback
│   │   │   └── security/       # Sentinel prompt-injection gate & Ed25519 signing
│   │   ├── tests/              # Pytest suite
│   │   ├── .env.example        # Environment variable template
│   │   └── requirements.txt
│   └── *.py                    # Standalone prototype agent scripts
└── frontend/             # React + Vite web dashboard
    └── src/
        ├── api.js              # Backend API client (default: http://localhost:8000)
        └── pages/              # Overview, Evidence, GitHub, Verification, Assessment,
                                # Passport, Employer Portal, Review Queue, Privacy & Settings
```

> **Note:** Always run the backend from **`ai/backend/`** (not any legacy root `backend/` folder).

## Quick Start

### 1. Backend (`http://127.0.0.1:8000`)

```powershell
cd ai\backend
pip install -r requirements.txt
copy .env.example .env
```

For quick local setup without PostgreSQL, set this in `ai\backend\.env`:

```env
DATABASE_URL=sqlite:///./verity.db
LLM_OFFLINE_FALLBACK=true
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173
```

Then start the API server:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Health check: `http://127.0.0.1:8000/health`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Frontend (`http://localhost:5173`)

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

*(On Windows PowerShell, if `npm` script execution is blocked, use `npm.cmd install` and `npm.cmd run dev`.)*

### 3. Optional: Live Local LLM (Ollama)

By default, if Ollama is not running and `LLM_OFFLINE_FALLBACK=true`, agents fall back transparently to deterministic extraction. To enable live local LLM inference with zero code changes:

```powershell
ollama pull llama3.2:1b
```

## Key API Endpoints

| Feature | Endpoints |
|---|---|
| Core Pipeline | `GET /health`, `POST /api/analyze`, `POST /api/submit-assessment`, `GET /api/candidates`, `GET /api/candidates/{id}` |
| Privacy Consent | `GET /api/candidates/{id}/consent`, `PUT /api/candidates/{id}/consent` |
| Proof Signing & Integrity | `POST /api/candidates/{id}/proof`, `GET /api/proofs`, `GET /api/proofs/{proof_id}`, `POST /api/proofs/verify` |
| Employer Search | `GET /api/employers/search?skill=python&min_score=0` |
| Human-in-the-Loop Reviews | `GET /api/reviews/pending`, `POST /api/reviews/quarantine/{id}/decide`, `POST /api/reviews/candidate/{id}/flag`, `POST /api/reviews/{id}/decide` |

## Running Tests & Production Build

```powershell
# Backend tests
cd ai\backend
python -m pytest -v

# Frontend build check
cd ..\..\frontend
npm run build
```
