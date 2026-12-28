# PlacementPath 2.0 — Your Personal AI Placement Preparation Mentor

PlacementPath 2.0 is a student-focused full-stack placement preparation platform designed to guide computer science and engineering students from baseline skill onboarding to daily structured practice, progress analytics, interview readiness, ATS resume building, and career opportunity tracking.

> **Branch:** `restructure/v2.0` · **API Version:** `2.0.0` · **Backend Tests:** `76/76 passing` · **AI Mode:** Zero-cost Deterministic Intelligence by default (optional Gemini / OpenAI-compatible enhancement via server-side `.env`)

---

## 1. Problem Statement & Target Users

**Problem:** Engineering students preparing for software developer internships and campus/off-campus placements typically juggle disconnected spreadsheets, random coding sheets, generic to-do lists, static resume templates, and scattered job portals. They struggle to answer six daily questions:
1. *What should I learn?*
2. *Where should I learn it?*
3. *What should I practise today?*
4. *Am I actually improving independently?*
5. *What are my weak topics and pending revisions?*
6. *Which opportunities match my current profile?*

**Target Users:** Undergraduate and graduate software engineering students (2nd–4th year) preparing for Software Engineer, Backend, Frontend, Full-Stack, Data, and AI internships or entry-level roles.

---

## 2. Key Features (Simplified 6+2 Student Navigation)

### Main Navigation
- **Dashboard (Daily Preparation Command Centre):** Personalized greeting, target role & deadline countdown, above-the-fold **Today's Preparation Plan** strictly capped to the student's daily study budget with direct external links (`Start ↗`), `Done` / `Reschedule` / `Skip`, upcoming spaced-repetition revisions, live AI Mentor daily recommendation, and a compact **Career & Placement Pulse** (upcoming deadlines, scheduled interviews, resume priority, active company prep plans).
- **My Preparation (Unified 6-Track Learning Studio):**
  - **Data Structures & Algorithms:** 17-topic progression (`Programming Fundamentals` → `Dynamic Programming`) with 55 curated, direct-linked LeetCode, HackerRank, and GeeksforGeeks problems, granular 6-state attempt tracking (`Not started`, `Attempted unable`, `Solved independently`, `Solved with hints`, `Solved after viewing solution`, `Needs revision`), automatic spaced-repetition intervals (`1d` / `3d` / `7d → 14d → 30d → 60d`), and transparent multi-factor topic mastery.
  - **Aptitude & Logical Reasoning:** 14 structured topics with verified IndiaBix guides and practice links.
  - **Development & Projects:** 8 engineering paths + custom project milestone tracker with repository URLs.
  - **AI & Technical Skills:** 10 prerequisite-ordered paths from AI Fundamentals to RAG using official Microsoft Learn and Python/PostgreSQL documentation.
  - **Core Computer Science:** OOP, DBMS, Operating Systems, and Computer Networks.
  - **Communication Skills:** 6 topics (JAM, GD, Self-Introduction, English, STAR Behavioral, HR) with manual practice & reflection logging.
- **My Progress:** Unified analytics combining roadmap completion, unique coding problems solved (strictly separating **independent** vs. **assisted** solutions without double-counting reattempts), weak topics, spaced-repetition queue, weekly activity charts, transparent track-aware **Placement Readiness Score** (never penalizing disabled optional tracks and never claiming hiring probability), and honest manual vs. external profile separation.
- **Interview Preparation Studio:**
  - **Practice Studio (11 Domains):** 35 rubric-backed questions spanning Java, DSA, OOP, DBMS, OS, Computer Networks, Software Development, Project-Based, HR, Behavioral, and JAM & Communication, with written evaluation (`55% Concept Coverage + 25% Clarity & Structure + 20% Depth & Examples`), 1–5 confidence ratings, improvement notes, and weak-question reattempt queue. *(Written text evaluation only — no automated voice or facial evaluation claimed.)*
  - **AI Mock Interview Sessions, History & Study Question Bank.**
- **Opportunities (`Discover` · `Saved` · `Applications` · `Company Prep`):**
  - Legitimate public JSON feeds (`Remotive`, `Arbeitnow`, optional env-keyed `Adzuna India`) plus manual official portal imports with SHA-256 deduplication and eligibility/source filters.
  - 9-status **Application Tracker** (`Saved`, `Applied`, `Assessment scheduled`, `Assessment completed`, `Interview scheduled`, `Interview completed`, `Offer received`, `Rejected`, `Withdrawn`) with audit `status_history`, duplicate prevention (`409 Conflict`), and zero automatic application submission.
  - **Company-Specific Preparation Planner:** Derives skill gaps, verified curriculum links, and project talking points from pasted JDs without fabricating company hiring rounds or leaked questions.
- **My Profile (Consolidated Career Hub):**
  - `Career Overview` (inline profile editor + explicit External AI Resume Consent toggle)
  - `Resume Builder` (3 ATS templates: `Classic ATS`, `Modern Clean`, `Compact Technical`, section ordering, multi-version management, live preview, pure-Python text-selectable **PDF export**, and role-specific suggestions requiring explicit student approval)
  - `Resume Analysis` (sanitized deterministic **JD Matcher** + uploaded PDF analyzer & version comparison)
  - `Projects & Portfolio` (Development milestone import, architecture & verified metrics tracking, confirmed "Add to Resume", certifications, PDF upload/download)
  - `Coding Profiles` (public LeetCode GraphQL sync with 30s cooldown + honest manual links for HackerRank/GeeksforGeeks)
  - `Skills`

### Secondary Navigation
- **AI Mentor:** 4-tab studio (`AI Mentor Chat`, `Smart Planner & Guidance` with Standard / Light Day / Exam Period study modes, `Guided DSA Coach` 6-stage progressive ladder with explicit Stage 6 confirmation gate, and honest `Weekly Review`).
- **Settings:** Account security, theme, study preferences, OAuth connections, and System Diagnostics (`/health` & `/health/ready`).

---

## 3. Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, Vite 4, JavaScript (ES Modules), Recharts, Lucide Icons, custom responsive CSS |
| **Backend** | Python 3.12, FastAPI 0.115+, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic, `pypdf` |
| **Database** | PostgreSQL 16 (relational integrity + JSONB + `CHECK`/`UNIQUE` constraints) |
| **Authentication & Security** | Argon2 (`pwdlib`), HS256 JWT (`PyJWT`), Authlib OAuth 2.0 (Google & GitHub), HTTP security headers, sliding-window rate limiter |
| **DevOps & CI** | Multi-arch Docker (`linux/arm64` & `linux/amd64`), Docker Compose, GitHub Actions CI (`.github/workflows/ci.yml`) |

---

## 4. System Architecture

```mermaid
flowchart LR
    UI["React 19 + Vite SPA\n(6+2 Student Navigation)"] -->|"HTTPS / REST + JWT"| API["FastAPI Backend\n(156 Endpoints · 121 Paths)"]
    API --> AUTH["Auth, Ownership &\nRate Limiter"]
    AUTH --> PREP["Preparation & Spaced\nRepetition Engine"]
    AUTH --> MENTOR["AI Mentor Central\nIntelligence Layer"]
    AUTH --> CAREER["Career Consolidation\n(Resume PDF, JD Match,\nInterview Studio, Prep)"]
    PREP --> PG[("PostgreSQL 16\n(Alembic Migrations)")]
    MENTOR --> PG
    CAREER --> PG
    MENTOR -->|"Deterministic Default\n(Optional Gemini/OpenAI)"| LLM["Modular AI Provider\nAdapter"]
    CAREER -->|"Permitted Public APIs"| EXT["LeetCode GraphQL /\nRemotive / Arbeitnow"]
```

### Database Architecture Overview
- Managed exclusively through reviewed Alembic migrations (`alembic upgrade head` → `c8a4f2d19b30`).
- Core student tables include `users`, `student_profiles`, `daily_tasks`, `dsa_problems`, `dsa_completions`, `coding_problem_attempts`, `topic_resource_progress`, `development_milestones`, `communication_sessions`, `skills`, `roadmap_tasks`, `coding_profiles`, `ai_chat_sessions`, `ai_chat_messages`, `dsa_guidance_logs`, `portfolios`, `portfolio_projects`, `portfolio_certifications`, `resume_analyses`, `resume_builder_versions`, `mock_interview_sessions`, `mock_interview_answers`, `interview_question_attempts`, `job_opportunities`, `saved_opportunities`, `applications`, `company_prep_plans`, and `readiness_snapshots`.

### AI Mentor Architecture (Deterministic First, Optional External LLM)
- **Deterministic by Default (`$0` cost):** All student metrics, daily schedules, adaptive recommendations, 6-stage DSA guidance, JD matching, and weekly reviews run deterministically against PostgreSQL and a curated verified resource catalogue — zero hallucinated stats or URLs.
- **Optional External LLM:** Configured solely via server-side environment variables (`AI_PROVIDER`, `GEMINI_API_KEY`, `OPENAI_API_KEY`). Outbound prompts strip PII, enforce 20s timeouts, validate responses against empty/HTML/corrupt outputs, and automatically fall back to deterministic mode on any provider failure.

---

## 5. Local Installation & Environment Setup

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 16

### 1. Backend Setup
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Populate DATABASE_URL, JWT_SECRET_KEY (32+ bytes), SESSION_SECRET_KEY (64+ chars) in backend/.env
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend Setup
```bash
cd frontend
npm install
cp .env.example .env
# VITE_API_BASE_URL=http://localhost:8000
npm run dev -- --host 0.0.0.0 --port 5173
```

Open `http://localhost:5173` (interactive OpenAPI docs available locally at `http://localhost:8000/docs` when `ENVIRONMENT=development`).

---

## 6. Testing & Quality Verification

```bash
# Backend automated PostgreSQL integration & security tests (76 tests)
cd backend
.venv/bin/python -m unittest discover -s tests -v

# Frontend static analysis & production build
cd frontend
npm run lint
npm run build
```

---

## 7. Security, Known Limitations & Future Improvements

- **Security:** See [SECURITY.md](SECURITY.md) for authentication, student data isolation (`147/156` endpoints JWT-protected), prompt-injection resistance, JD sanitization, safe URL validation, and PDF upload hardening.
- **Deployment & Operations:** See [DEPLOYMENT.md](DEPLOYMENT.md) for production env vars, Docker, HTTPS/CORS, backups, and rollback steps.
- **Portfolio & Technical Deep Dive:** See [PROJECT_EXPLANATION.md](PROJECT_EXPLANATION.md) and [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md).
- **Student Pilot Plan:** See [PILOT_PLAN.md](PILOT_PLAN.md).

### Known Limitations
1. **In-Memory Rate Limiter:** Process-local sliding-window limiter; replace with Redis before multi-worker public deployment.
2. **External LLM Keys Unconfigured by Default:** Gemini and OpenAI-compatible adapters are unit-tested via mocked providers/failure paths; live paid API calls require supplying your own API key in `backend/.env`.
3. **Pure-Python ATS PDF Typography:** Uses standard Type1 Helvetica/Helvetica-Bold WinAnsi encoding for zero native dependency portability across ARM64/x86_64; non-Latin scripts are omitted in exported PDFs.
4. **External Coding Platform APIs:** Only LeetCode exposes public solved counts via GraphQL; HackerRank and GeeksforGeeks rely on direct profile links and honest manual tracking.
5. **Local Disk Uploaded Resume Storage:** Uploaded PDFs are stored under `~/.placementpath/resumes`; migrate to encrypted S3/R2 object storage before stateless cloud scaling.
6. **Dormant Legacy Tables:** 9 historical V1.1 college tables remain dormant in PostgreSQL (zero active routes/models) to ensure safe non-destructive rollback until explicitly archived/dropped.

### Future Improvements
- Redis-backed distributed rate limiting and refresh-token rotation with email verification/password reset.
- S3/Cloudflare R2 encrypted object storage for uploaded PDFs.
- Optional live LLM evaluation benchmarks when an API key is provisioned.
