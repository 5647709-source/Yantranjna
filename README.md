# Yantrajna — VERITY Proof of Work

![Track](https://img.shields.io/badge/Incursion%202027-RP--4-2E7D32)
![Backend](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python-009688)
![Frontend](https://img.shields.io/badge/Frontend-React%2018%20%7C%20Vite-61DAFB?logo=react&logoColor=000)
![Security](https://img.shields.io/badge/Signing-Ed25519%20%2B%20SHA--256-B7A56A)
![Tests](https://img.shields.io/badge/Pytest-11%20passed-4CAF50)

> **Verified, Privacy-First Skill Records Built From Real Work**  
> **Team:** Yantrajna · **College:** MITACSC, Pune · **Event:** GDG DIT × Incursion 2027 (Track **RP-4**)

---

## Overview

Self-reported résumé skills and copied projects make it difficult for employers to trust candidate claims. **Yantrajna (VERITY)** is a privacy-first proof-of-work platform that cross-checks candidate evidence—**résumé PDFs, certificates, and real GitHub repositories**—through a security-gated multi-agent verification pipeline, a targeted **10-question skill assessment**, and a **deterministic scoring rubric (50% assessment + 35% GitHub evidence + 15% verified certificate)**.

Candidates retain full control over exactly which personal fields and skills they disclose, and every issued **Proof Card** is cryptographically signed (**Ed25519 + SHA-256**) so any tampering is immediately detected.

---

## Architecture & Verification Flow

```mermaid
flowchart LR
    U["Candidate (React UI)"] --> S["Sentinel Security Gateway<br/>(PDF & Prompt-Injection Check)"]
    S -- "QUARANTINE" --> R["Human-in-the-Loop<br/>Review Queue"]
    S -- "CLEAN" --> A1["Resume Agent"]
    S -- "CLEAN" --> A2["Certificate Agent<br/>(pyHanko + URL + Name)"]
    S -- "CLEAN" --> A3["GitHub Agent<br/>(Languages, Commits, README)"]
    A1 --> A4["Assessment Agent<br/>(10 Targeted MCQs)"]
    A2 --> A4
    A3 --> A4
    A4 --> SC["Scoring Agent<br/>(50 / 35 / 15 Rubric)"]
    SC --> P["Privacy Consent &<br/>Ed25519 Proof Signing"]
    P --> E["Employer Portal<br/>(Search & Verify Signature)"]
```

---

## Key Features

| Feature | Description |
|---|---|
| **Sentinel Security Gateway** | Validates uploaded PDF size (≤ 5 MB) and magic bytes, and screens résumés, certificates, and GitHub READMEs for prompt-injection attempts—routing suspicious submissions to a human review queue. |
| **Multi-Agent Verification Pipeline** | Independent Résumé, Certificate (`pyHanko` signature, verification URL & name-match checks), GitHub (`languages`, recent commits, README, red flags), Assessment (10 targeted MCQs), and Scoring agents. |
| **Deterministic Scoring & Transparency** | Objective **50 / 35 / 15** rubric computed in Python; the LLM writes factual summary text only—with automatic transparent deterministic fallback when Ollama is offline. |
| **Privacy-First Selective Disclosure** | Candidates toggle `share_name`, `share_college`, and individual skills before generating a Proof Card (**private by default**). |
| **Tamper-Evident Proof Cards** | Ed25519 digital signature + SHA-256 hash verification, including a live **Simulate tamper attack** button and independent employer verification by Proof ID. |
| **Employer Verification Portal** | Search consenting candidates by verified skill and minimum score, automatically excluding unconsented or tampered cards. |
| **Human-in-the-Loop Review Queue** | Approve or reject quarantined submissions and flagged candidate reviews with reviewer notes. |

### Deterministic Scoring Rubric

| Signal | Max Points | Rule |
|---|---|---|
| **Targeted Skill Assessment** | `50` | Proportional to correct answers for that skill |
| **GitHub Evidence** | `35` | Skill verified in repo (`-10` penalty if red flags are present) |
| **Verified Certificate** | `15` | `VERIFIED` status (signature/URL + name match) covering the skill |
| **Total** | **`100`** | `>= 70`: `VERIFIED` · `40–69`: `SUPPORTED` · `< 40`: `UNVERIFIED` |

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, React Router, CSS |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic |
| **Database** | SQLAlchemy (SQLite for quick local demo · PostgreSQL-ready) |
| **AI & Security** | LangChain, Ollama (`llama3.2:1b`), Sentinel prompt-injection screening, `pypdf`, `pyHanko`, `cryptography` (Ed25519 + SHA-256) |
| **Integrations & Testing** | GitHub REST API, Pytest |

---

## Repository Structure

```text
Yantranjna/
├── ai/
│   ├── backend/                  # Active FastAPI backend (use this folder!)
│   │   ├── app/
│   │   │   ├── main.py           # FastAPI routes (pipeline, consent, proofs, search, reviews)
│   │   │   ├── models.py         # SQLAlchemy models
│   │   │   ├── database.py       # PostgreSQL or SQLite engine setup
│   │   │   ├── agents/           # Resume, Certificate, GitHub, Assessment, Scoring + fallback
│   │   │   └── security/         # Sentinel gate & Ed25519 signing utilities
│   │   ├── tests/                # Pytest suite (unit + integration tests)
│   │   ├── .env.example          # Environment variable template
│   │   └── requirements.txt
│   └── *.py                      # Standalone prototype agent scripts
└── frontend/                     # React + Vite web dashboard
    └── src/
        ├── api.js                # Backend API client (default: http://localhost:8000)
        └── pages/                # Welcome, Overview, Evidence Vault, GitHub Intelligence,
                                  # Verification Centre, Skill Assessment, Skill Passport,
                                  # Employer Portal, Review Queue, Privacy & Settings
```

> **Note:** Always run the backend from **`ai/backend/`**.

---

## Quick Start

### 1. Clone & Configure Backend (`http://127.0.0.1:8000`)

```powershell
git clone https://github.com/5647709-source/Yantranjna.git
cd Yantranjna\ai\backend
pip install -r requirements.txt
copy .env.example .env
```

For quick local setup without PostgreSQL, set the following in `ai\backend\.env`:

```env
DATABASE_URL=sqlite:///./verity.db
LLM_OFFLINE_FALLBACK=true
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173
```

Start the backend server:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- **Health Check:** `http://127.0.0.1:8000/health`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`

### 2. Start Frontend (`http://localhost:5173`)

Open a second terminal:

```powershell
cd Yantranjna\frontend
npm install
npm run dev
```

*(On Windows PowerShell, if `npm` script execution is restricted, use `npm.cmd install` and `npm.cmd run dev`.)*

### 3. Optional: Live Local LLM (Ollama)

When `LLM_OFFLINE_FALLBACK=true` and Ollama is not running, the pipeline transparently falls back to deterministic extraction so the full app works out of the box. To enable live local LLM inference with zero code changes:

```powershell
ollama pull llama3.2:1b
```

---

## API Reference

| Module | Method & Path | Purpose |
|---|---|---|
| **Health** | `GET /`, `GET /health` | Server status check |
| **Core Pipeline** | `POST /api/analyze` | Run Sentinel + Resume, Certificate, GitHub & Assessment agents |
| | `POST /api/submit-assessment` | Score answers using 50/35/15 rubric & save candidate record |
| | `GET /api/candidates`, `GET /api/candidates/{id}` | Retrieve candidate records |
| **Privacy Consent** | `GET /api/candidates/{id}/consent` | Read selective disclosure settings (private by default) |
| | `PUT /api/candidates/{id}/consent` | Save `share_name`, `share_college`, and disclosed skills |
| **Proof Signing** | `POST /api/candidates/{id}/proof` | Issue privacy-filtered, Ed25519-signed Proof Card |
| | `GET /api/proofs` | List issued Proof Cards |
| | `GET /api/proofs/{proof_id}` | Independently verify stored Proof Card integrity |
| | `POST /api/proofs/verify` | Verify arbitrary payload + signature (tamper detection) |
| **Employer Portal** | `GET /api/employers/search?skill=&min_score=` | Search verified, consenting, non-tampered Proof Cards |
| **Human Reviews** | `GET /api/reviews/pending` | List quarantined submissions & flagged candidates |
| | `POST /api/reviews/quarantine/{id}/decide` | Approve or reject a Sentinel-quarantined submission |
| | `POST /api/reviews/candidate/{id}/flag` | Queue a candidate for manual review |
| | `POST /api/reviews/{id}/decide` | Approve or reject a flagged candidate review |

---

## Testing & Verification

```powershell
# Backend test suite (11 tests passing)
cd ai\backend
python -m pytest -v

# Frontend production build
cd ..\..\frontend
npm run build
```

---

## License

Licensed under the terms of the [LICENSE](LICENSE) file in this repository.
