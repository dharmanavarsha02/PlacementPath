# PlacementPath

PlacementPath is a full-stack placement preparation and college placement-management platform built for computer science students, faculty coordinators, and college administrators. It unifies structured preparation tracking, deterministic DSA spaced-repetition analytics, a modular AI preparation mentor, a smart PDF resume analyzer, interactive rubric-scored mock interviews, permitted job & internship discovery, an explainable 7-pillar Placement Readiness Dashboard, and a privacy-aware multi-tenant college platform in one PostgreSQL-backed application.

**Current Branch:** `development/v1.1` (Phases 1–9 implemented & verified locally)  
**AI Runtime Mode:** Currently configured in **zero-cost deterministic fallback mode** (`AI_PROVIDER=auto`, no external LLM API key configured). All assistant, resume, and mock interview workflows run deterministically without paid AI credentials until an optional Gemini or OpenAI-compatible API key is added to `backend/.env`. *(Live external LLM calls have not been billed/tested; see [DEPLOYMENT.md](DEPLOYMENT.md) for secure configuration steps.)*

---

## Documentation Index
- **[`ARCHITECTURE.md`](ARCHITECTURE.md)** — System architecture, Mermaid diagrams, DB domain model, and key design decisions
- **[`DEPLOYMENT.md`](DEPLOYMENT.md)** — ARM64/AMD64 Docker Compose, production env vars, PostgreSQL backup/restore, CI/CD, and hosting trade-offs
- **[`SECURITY.md`](SECURITY.md)** — Auth/JWT/OAuth model, RBAC & college isolation matrix, student privacy protections, file upload controls, and remaining risks
- **[`INTERVIEW_GUIDE.md`](INTERVIEW_GUIDE.md)** — Resume pitches, core algorithms, real bugs solved, and 20+ software engineering interview Q&As
- **[`ROADMAP.md`](ROADMAP.md)** — Complete Phase 1–9 implementation status
- **[`DEVELOPMENT_LOG.md`](DEVELOPMENT_LOG.md)** — Detailed engineering changelog across every development session

---

## Implemented Features (Foundation + Phases 1–9)

### Core Foundation
- Argon2 + JWT HS256 email/password auth, Google & GitHub OAuth 2.0 foundation (single-use hashed code exchange), personalized dashboard, DSA Problem Tracker, Skills Tracker, Learning Roadmap, Job Application Tracker, Portfolio/Projects/Certifications manager, Daily Tasks, Activity Feed, and Settings.

### Phase 1 — Connected Coding Profiles
- Public LeetCode GraphQL sync with 30s per-profile cooldown, structured error handling (404/429/503), student-defined goals, explicit linked-handle vs. verified-ownership labeling, plus honest manual progress tracking & profile links for GeeksforGeeks and HackerRank.

### Phase 2 — Intelligent DSA Analytics
- Explainable topic mastery, weak-topic & uncovered-core-topic detection, difficulty mix vs. student targets (`dsa_targets`), 8-week/6-month charts, 30-day consistency heatmap & streaks, and PostgreSQL-persisted spaced repetition scheduling (`1 → 3 → 7 → 14 → 30 → 60` days).

### Phase 3 — AI Placement Preparation Assistant
- Modular `AIProvider` adapter (`GeminiProvider`, `OpenAICompatibleProvider`, `DeterministicFallbackProvider`), PostgreSQL-persisted AI Mentor Chat with sliding-window rate limiting, Intelligent Daily Study Planner (1-click apply to Today's Tasks), Role-Based Skill Gap Analysis, Dynamic Learning Roadmap generator, and Phase 2-powered DSA recommendations.

### Phase 4 — Smart Resume Analyzer
- Reuses secure server-side PDF storage (`~/.placementpath/resumes`, `chmod 0700/0600`), pure-Python `pypdf` extraction, boundary-safe technical skill extraction, section/impact detection, target JD comparison with explainable weighted score (`45% Skills + 20% Keywords + 20% Structure + 15% Impact`, explicit non-ATS framing), version history (`resume_analyses`), side-by-side version comparison, and 1-click Skills/Roadmap integration.

### Phase 5 — AI Interview Preparation
- 25-question curated bank across Java, DSA, DBMS, OS, Computer Networks, OOP, and Behavioral/HR; structured mock interview sessions (`mock_interview_sessions`, `mock_interview_answers`); server-side model-answer hiding until submitted; deterministic 3-part rubric evaluation (`55% Concepts + 25% Clarity + 20% Depth`); History & Progress charts; 100% preservation of the original Study Question Bank.

### Phase 6 — Job and Internship Discovery
- Permitted public APIs (`RemotivePublicProvider`, `ArbeitnowPublicProvider`, optional credential-gated `AdzunaIndiaProvider`) + Manual Official Listing Import (never scrapes restricted sites or invents vacancies), SHA-256 deduplication, expired-deadline detection, multi-criteria filtering, explainable Skills+Resume+Role compatibility scoring, and 1-click tracking into Job Applications, Skills Tracker, and Learning Roadmap.

### Phase 7 — Placement Readiness Dashboard
- Unified explainable Placement Readiness Score combining **7 real-data pillars** (`25% DSA + 15% Technical Skills + 15% Coding Consistency + 15% Interview Preparation + 15% Resume Readiness + 10% Project Portfolio + 5% Application Activity`) with transparent per-pillar formulas, explicit non-predictive disclaimer, target-role preview mode, daily PostgreSQL snapshots (`readiness_snapshots`), Recharts profile & history charts, and prioritized next-best-step recommendations.

### Phase 8 — College-Level Placement Management Platform
- **RBAC:** `student`, `faculty`, and `admin` roles enforced server-side (no public admin registration; safe CLI bootstrap at `backend/scripts/promote_admin.py`).
- **Admin Console:** Multi-tenant college isolation (`college_id`), Departments, Academic Batches, Sections, Student Enrollment, User Role Management, Explicit Faculty Batch/Section Scope Grants, and Immutable Audit Logs (`audit_logs`).
- **Faculty Dashboard:** Strict scope & student-consent boundaries, Readiness Distribution, DSA Topic & Skill Gap charts, Batch Summaries, Support-Needed Alerts, Faculty-Assigned Preparation Tasks with completion monitoring, and CSV Formula-Safe Student & Batch Report Exports (`text/csv`).
- **Student College Tasks:** Enrollment details, explicit `share_progress_with_faculty` privacy toggle (resumes, AI chats, and interview transcripts are **never** shared), and task status tracking.

### Phase 9 — Production Readiness & Quality Assurance
- **Security Hardening:** HTTP security headers middleware, production HTTPS cookie & HSTS switches, auth brute-force rate limiting, account deactivation enforcement, `%PDF-` magic-byte upload validation, and structured request latency logging.
- **Performance & Quality:** Route-level `React.lazy` code-splitting + Vite manual vendor chunks (initial bundle reduced by **87%**: `520 kB` → **`66.86 kB`**), backwards-compatible API pagination (`limit`/`offset`), and **0 ESLint errors/warnings** across the entire frontend repository.
- **DevOps:** Multi-arch (`linux/arm64` + `linux/amd64`) `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, `/health` & `/health/ready` DB probes, and GitHub Actions CI (`.github/workflows/ci.yml`).

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, Vite, JavaScript (ESM), Recharts, Lucide React, CSS |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic, `httpx`, `pypdf` |
| **Database** | PostgreSQL 16 (25+ normalized tables, JSONB, CHECK constraints, indexed FKs) |
| **Auth & Security** | Argon2 (`pwdlib`), JWT (`HS256`), Authlib OAuth 2.0, Sliding-Window Rate Limiter, Security Headers |
| **DevOps & CI** | Multi-arch Docker / Docker Compose, Nginx, GitHub Actions CI |

---

## Local Setup & Quick Start

```bash
# 1. Backend (Python 3.12 + PostgreSQL 16)
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Fill DATABASE_URL, JWT_SECRET_KEY, SESSION_SECRET_KEY (never commit .env)
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 2. Frontend (Node.js 20+)
cd frontend
npm install
npm run dev
```

Or run the entire stack via Docker Compose (see [`DEPLOYMENT.md`](DEPLOYMENT.md)).

---

## Verification Results & Project Metrics

### Codebase & Architecture Statistics
- **Source Files & LOC:** **145** source files (**50,789** lines of code across backend Python, Alembic migrations, automated tests, React JSX, and CSS; **157** files / **52,101** lines including docs & DevOps configs)
- **REST API Surface:** **125** HTTP endpoints across **96** OpenAPI paths
- **Database Schema:** **36** PostgreSQL domain tables (`37` including `alembic_version`) managed by **13** reviewed Alembic migrations
- **Frontend Modules:** **18** React pages (code-split via `React.lazy` + Rollup `manualChunks`)

### Automated & Live Verification
- **Backend Automated Tests (`unittest` + PostgreSQL 16 transactional savepoints):** **46 / 46 passing** (`11.62s`) across 10 test modules (`test_coding_profiles`, `test_leetcode_service`, `test_dsa_analytics`, `test_ai_assistant`, `test_resume_analyzer`, `test_mock_interview`, `test_job_discovery`, `test_readiness`, `test_college_platform`, `test_security_and_production`).
- **Frontend ESLint (`cd frontend && npm run lint`):** **0 errors, 0 warnings** across the entire repository.
- **Frontend Production Build (`cd frontend && npm run build`):** **PASS** (`7.32s`, `0` chunk-size warnings, main app chunk `66.86 kB` / `18.56 kB` gzip).
- **Live Browser End-to-End QA:** Verified across all 9 phases, all 3 roles (`Admin`, `Faculty`, `Student`), all 11 core application views, and desktop (`1440×900`) + mobile (`390×844`) viewports with **0 console errors** and **0 HTTP 4xx/5xx errors**.
- **Docker Verification Status:** Multi-arch (`linux/arm64` + `linux/amd64`) Dockerfiles and `docker-compose.yml` are prepared and reviewed; Docker Engine is not installed on the local development host, so live `docker compose up --build` execution remains pending verification on a Docker-enabled host.

---

## Known Limitations & Deployment Requirements
1. **AI Provider Mode:** Currently runs in deterministic fallback mode (`deterministic_fallback`); external Gemini/OpenAI prose enhancement requires configuring an API key in `backend/.env` and verifying live quota/latency before claiming live LLM output.
2. **Pre-Production Scaling Requirements:** Before launching publicly to hundreds of concurrent users, deploy behind HTTPS/TLS termination, move the process-local rate limiter to Redis for multi-worker deployments, migrate local PDF resume storage (`~/.placementpath/resumes`) to encrypted S3/R2 object storage if running ephemeral containers, and add transactional email verification/password reset.
3. **Scanned Resume PDFs:** Image-only PDFs without embedded text require OCR and are rejected with a clear `422` validation error.
4. **Public Job Feeds:** Unauthenticated public APIs (Remotive, Arbeitnow) skew toward global remote listings; India-specific high-volume feeds require optional Adzuna India API credentials or manual official portal imports.
