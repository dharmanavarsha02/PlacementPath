# PlacementPath

PlacementPath is a full-stack placement preparation platform designed for computer science students preparing for software engineering internships and full-time roles. It combines structured preparation tracking, deterministic DSA analytics, a modular AI preparation mentor, a smart PDF resume analyzer, interactive mock interviews, and student-focused job & internship discovery in one PostgreSQL-backed web application.

**Current Branch:** `development/v1.1` (Phases 1–6 implemented)  
**AI Runtime Mode:** Currently configured in **zero-cost deterministic fallback mode** (`AI_PROVIDER=auto` with no external LLM API key configured). All assistant, resume, and mock interview workflows operate fully offline/locally with deterministic analytics and rule-based coaching until an optional Gemini or OpenAI-compatible API key is added to `backend/.env`.

---

## Implemented Features (V1.0 Foundation + Phases 1–6)

### Core Platform Foundation
- **Authentication & Security:** Email/password registration and login with Argon2 password hashing, HS256 JWT bearer auth, and Google/GitHub OAuth login foundation (one-time hashed code exchange). Strict per-user ownership enforcement (`user_id == current_user.id`) across student resources.
- **Dashboard & Daily Execution:** Personalized dashboard with KPIs, weekly Recharts visualizations, daily task management, learning streak tracking, and activity feed.
- **Core Trackers:** DSA Problem Tracker (with automatic completion logging), Technical Skills Tracker, Learning Roadmap (weekly milestones), Job Application Tracker, Portfolio/Projects/Certifications manager, and User Settings/Preferences.

### Phase 1 — Connected Coding Profiles
- Link LeetCode handles with strict format validation and real-time public GraphQL statistics retrieval (Easy / Medium / Hard / Total solved).
- Per-profile 30-second sync cooldown, structured error handling (404 invalid user, 429 rate-limited, 503 upstream timeout), and student-defined solved goals (`target_solved`).
- Transparent distinction between **linked public usernames** and verified account ownership.
- Supported profile links & manual progress tracking for **GeeksforGeeks** and **HackerRank** (where official public statistics APIs are unavailable), with zero stat fabrication.

### Phase 2 — Intelligent DSA Analytics
- Topic-wise mastery analysis, weak-topic identification with transparent calculation formulas, and uncovered core placement topics.
- Difficulty-wise progress vs. student-defined targets (`dsa_targets` synced with `user_settings.daily_dsa_goal`).
- 8-week and 6-month trend charts, 30-day coding consistency heatmap, and streak metrics.
- PostgreSQL-persisted spaced repetition scheduling (`revision_count`, `last_revised_at`, `next_revision_at`, `confidence_level`) with interactive 1–5 recall scoring and personalized problem recommendations.

### Phase 3 — AI Placement Preparation Assistant
- Modular provider architecture (`GeminiProvider`, `OpenAICompatibleProvider`, `DeterministicFallbackProvider`) with zero hardcoded secrets and automatic fallback.
- **AI Mentor Chat:** PostgreSQL-persisted chat sessions/messages (`ai_chat_sessions`, `ai_chat_messages`) grounded in the student's actual DSA, skills, roadmap, and interview data, protected by sliding-window rate limiting.
- **Intelligent Daily Study Planner:** Weak-topic-prioritized schedules with 1-click persistence to Today's Tasks.
- **Role-Based Skill Gap Analysis:** Alias-normalized comparison against target roles with official documentation links and 1-click Skills Tracker import.
- **Dynamic Learning Roadmap & DSA Recommendations:** Adaptive multi-week milestones with 1-click Roadmap saving and Phase 2-powered problem suggestions.

### Phase 4 — Smart Resume Analyzer
- Reuses secure server-side PDF storage (`~/.placementpath/resumes` with UUID filenames and restrictive file permissions).
- Pure-Python PDF text extraction (`pypdf`) with validation against encrypted or scanned image-only PDFs.
- Automatic extraction of technical skills (boundary-safe canonical taxonomy), sections (Education, Experience, Projects, Certifications), GitHub/LinkedIn links, quantified metrics, and action verbs.
- Target job description comparison with an **explainable compatibility score** (`45% Skill Match + 20% Keywords + 20% Structure + 15% Impact`) — explicitly framed as a preparation heuristic, not a guaranteed ATS score.
- Version history (`resume_analyses` JSONB table), side-by-side version comparison (`GET /resume-analyzer/compare`), Recharts score visuals, and 1-click Skills Tracker / Learning Roadmap integration.

### Phase 5 — AI Interview Preparation
- 25-question curated bank spanning **Java, DSA, DBMS, OS, Computer Networks, OOP, and Behavioral/HR** with concept rubrics and model reference answers.
- Structured mock interview sessions persisted in PostgreSQL (`mock_interview_sessions`, `mock_interview_answers`) with server-side answer hiding until submitted.
- Deterministic 3-part rubric evaluation (`55% Key Concept Coverage + 25% Clarity & Structure + 20% Technical Depth & Examples`) with instant matched/missed concept chips, improvement tips, and optional LLM coaching hook.
- Interview History & Progress analytics charts while fully preserving the original Study Question Bank checklist (`/interviews/progress`).

### Phase 6 — Job and Internship Discovery
- Prioritizes internships, fresher, and entry-level roles suitable for Indian CS students and remote developers.
- **Permitted Data Sources Only:** Configurable public feed adapters for **Remotive Public API** and **Arbeitnow Public API** (no credentials required), optional **Adzuna India API** (activates only when credentials are configured), plus a **Manual Official Listing Import** workflow for verified company career portals and campus placement drives. Never scrapes restricted sites or invents vacancies.
- **Explainable Compatibility Scoring:** Combines Skills Tracker + latest Resume Analysis (`extracted_skills`) + Target Role (`60% Skill Overlap + 25% Role Alignment + 15% India/Fresher Fit`).
- Multi-criteria filtering (keyword, role, type, experience level, work mode, location, skill, disclosed stipend/salary, saved-only, and expired deadline toggle), SHA-256 duplicate detection, clear source attribution & sync timestamps.
- 1-click integrations with **Job Application Tracker** (`POST /jobs/{id}/track-application`), **Skills Tracker**, and **Learning Roadmap**.

### Upcoming Roadmap
- **Phase 7:** Unified Explainable Placement Readiness Dashboard
- **Phase 8:** College-Level Platform (Faculty/Admin RBAC & privacy-aware batch analytics)
- **Phase 9:** Production Readiness (Docker ARM64, CI/CD, full security & accessibility hardening)

See [`ROADMAP.md`](ROADMAP.md) and [`DEVELOPMENT_LOG.md`](DEVELOPMENT_LOG.md) for detailed architecture notes, API endpoints, database migrations, and interview study material.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, Vite, JavaScript (ES Modules), Recharts, Lucide React, CSS |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic, `httpx`, `pypdf` |
| **Database** | PostgreSQL 16 (JSONB, CHECK constraints, indexed foreign keys) |
| **Auth & Security** | Argon2 (`passlib`/`pwdlib`), JWT (`HS256`), Authlib OAuth 2.0, sliding-window in-memory rate limiter |
| **Development Environment** | Windows 11 ARM64 + WSL2 Ubuntu (backend & PostgreSQL) |

---

## Local Setup & Installation

### Prerequisites
- PostgreSQL 16 running locally (or in WSL2 Ubuntu on port `5432`)
- Python 3.12+
- Node.js 20+ and npm

### 1. Backend Setup
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env` from the template (never commit `backend/.env`):
```bash
cp .env.example .env
```

Review and apply Alembic database migrations:
```bash
alembic upgrade head
```

Start the FastAPI backend (`http://localhost:8000`):
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Configuration Requirements

All runtime configuration is loaded from `backend/.env` (see [`backend/.env.example`](backend/.env.example)). **Never hardcode or commit API keys, database passwords, or JWT/OAuth secrets.**

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | Yes | PostgreSQL connection URI (e.g., `postgresql+psycopg://user:pass@localhost:5432/placementpath`) |
| `JWT_SECRET_KEY` | Yes | Secret key for signing JWT access tokens |
| `SESSION_SECRET_KEY` | Yes | Minimum 64-character secret for OAuth session middleware |
| `FRONTEND_ORIGIN` | Yes | Allowed frontend origin (default `http://localhost:5173`) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Optional | Enables Google OAuth sign-in |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | Optional | Enables GitHub OAuth sign-in |
| `AI_PROVIDER` | Optional | `auto` (default), `fallback`, `gemini`, or `openai_compatible`. **Currently runs in deterministic fallback mode when no AI key is set.** |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Optional | Enables Google Gemini enhancement (default model `gemini-2.0-flash`) |
| `OPENAI_API_KEY` / `OPENAI_API_BASE` / `OPENAI_MODEL` | Optional | Enables any OpenAI-compatible endpoint |
| `JOB_FEED_PROVIDERS` | Optional | Comma-separated public feed IDs (default `remotive_public,arbeitnow_public,adzuna_india`) |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | Optional | Enables the Adzuna India official API feed |

---

## Testing & Verification Results

### Backend Automated Tests (`unittest` + PostgreSQL Transactional Savepoints)
All tests execute against real PostgreSQL 16 using `Session(..., join_transaction_mode="create_savepoint")` with automatic rollback so zero test data persists:
```bash
cd backend
.venv/bin/python -m unittest discover -s tests -v
```
- **Result:** **35 / 35 tests passing** across 7 test suites:
  - `test_coding_profiles.py` & `test_leetcode_service.py` (Phase 1)
  - `test_dsa_analytics.py` (Phase 2)
  - `test_ai_assistant.py` (Phase 3)
  - `test_resume_analyzer.py` (Phase 4)
  - `test_mock_interview.py` (Phase 5)
  - `test_job_discovery.py` (Phase 6)

### Frontend Quality & Build Checks
```bash
cd frontend
npx eslint src/CodingProfilesPage.jsx src/DsaAnalyticsPage.jsx src/AiAssistantPage.jsx src/ResumeAnalyzerPage.jsx src/InterviewsPage.jsx src/JobsPage.jsx src/components.jsx src/services/api.js
npm run build
```
- **ESLint:** **0 errors, 0 warnings** on all Phase 1–6 modules.
- **Vite Production Build:** **PASS** (`dist/` builds cleanly).

### Live Browser Verification
All Phases 1–6 have been verified end-to-end against the live React/Vite frontend (`http://localhost:5173`), FastAPI backend (`http://localhost:8000`), and PostgreSQL 16 database using an isolated test account.

---

## Known Limitations

1. **AI Provider Mode:** Currently runs in **deterministic fallback mode** (`active_provider: deterministic_fallback`). While all features (mentor chat, daily plans, skill gaps, resume feedback, mock interview rubric scoring) work end-to-end without paid APIs, deeper open-ended prose personalization requires setting `GEMINI_API_KEY` or `OPENAI_API_KEY` in `backend/.env`.
2. **Coding Profile Ownership Verification:** Linked LeetCode/GFG/HackerRank usernames reflect public profile data (or user-entered manual progress for GFG/HackerRank) and are explicitly marked as unverified linked handles rather than OAuth-verified account ownership.
3. **Resume PDF Extraction:** Scanned image-only PDFs without embedded text require OCR and are currently rejected with a clear `422` validation message. Resume scores are transparent heuristics and do not guarantee corporate ATS outcomes.
4. **Public Job Feeds:** Free unauthenticated public job APIs (Remotive, Arbeitnow) skew toward global remote/tech roles; India-specific high-volume feeds require configuring optional `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` or using the built-in Manual Official Listing Import for company portals and campus drives.
5. **Pre-Existing V1.0 Frontend Lint Warnings:** Six legacy V1.0 frontend files (`App.jsx`, `ApplicationsPage.jsx`, `Auth.jsx`, `DsaPage.jsx`, `ResumePage.jsx`, etc.) retain pre-existing `react-hooks/set-state-in-effect` ESLint warnings scheduled for cleanup in Phase 9.
6. **In-Memory Rate Limiter:** The sliding-window rate limiter (`backend/app/core/rate_limiter.py`) is process-local and intended for single-instance development; multi-worker production deployments should migrate to Redis in Phase 9.
