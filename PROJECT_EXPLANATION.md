# PlacementPath 2.0 — Project Explanation & Technical Interview Guide

> A factual engineering reference designed to explain PlacementPath 2.0 clearly in software engineering interviews and portfolio reviews. No user counts, hiring outcomes, or unverified metrics are fabricated here.

---

## 1. Problem Statement
Computer science students preparing for software developer internships and placements commonly rely on fragmented resources—spreadsheets for DSA tracking, disconnected coding sheets, generic to-do lists, static resume templates, and separate job boards. This fragmentation causes three concrete engineering/UX gaps:
1. **No Daily Clarity:** Students open multiple tools without a single time-boxed daily plan connected to their weak topics.
2. **Shallow Progress Tracking:** Binary "Solved / Unsolved" checkboxes hide whether a student solved a problem independently or after viewing an editorial, leading to false confidence and zero spaced repetition.
3. **Disconnected Career Preparation:** Preparation progress, projects, resumes, interview practice, and job applications live in silos rather than reinforcing one another.

---

## 2. Proposed Solution
**PlacementPath 2.0** is a unified, student-focused full-stack web application built around a single connected data loop:

`5-Step Onboarding` → `Daily Command Centre (Strict Time Budget + Direct External URLs)` → `6-Track Preparation & Granular Attempt Logging` → `Spaced Repetition & Topic Mastery` → `AI Mentor Central Intelligence` → `Consolidated Career Hub (ATS Resume Builder, JD Matching, Portfolio, 11-Domain Interview Studio, Applications & Company Prep)`.

Rather than building another online code editor or scraping restricted job boards, PlacementPath integrates cleanly with official learning platforms (LeetCode, HackerRank, GeeksforGeeks, IndiaBix, Microsoft Learn, official docs) while owning the intelligence, analytics, revision scheduling, and career-readiness workflow.

---

## 3. System Architecture & Major Modules

```text
React 19 + Vite SPA (Lazy-Loaded Route Chunks · 6+2 Student Navigation)
   │  REST / JSON + Bearer JWT
   ▼
FastAPI 2.0.0 API (156 Endpoints · 121 Paths · Pydantic v2 · Security Headers · Rate Limiter)
   ├── auth.py / oauth.py              -> Argon2, HS256 JWT, Google/GitHub OAuth exchange codes
   ├── onboarding.py                   -> 5-step intake & Daily Preparation Command Centre
   ├── preparation.py                  -> 6-track curriculum, 6-state attempts, spaced repetition
   ├── mentor.py                       -> Student intelligence, adaptive planner, 6-stage DSA coach, chat
   ├── career.py                       -> Career profile, ATS Resume Builder & PDF, JD match, Interview Studio, Company Prep
   ├── readiness.py / dsa_analytics.py -> Track-aware Placement Readiness & analytics
   └── job_opportunity.py / application.py / portfolio.py -> Permitted feeds, 9-status tracker, PDF storage
   │  SQLAlchemy 2 ORM (Parameterized Queries)
   ▼
PostgreSQL 16 (Alembic Migrations -> Head c8a4f2d19b30)
```

---

## 4. Technology Choices & Reasoning

| Decision | Choice | Engineering Reasoning |
| --- | --- | --- |
| **Backend Framework** | FastAPI + Pydantic v2 | Strict request/response schema validation at API boundaries, automatic OpenAPI docs, fast sync/async I/O, clean dependency injection (`get_db`, `get_current_user`). |
| **Database** | PostgreSQL 16 + SQLAlchemy 2 + Alembic | Relational integrity (`FOREIGN KEY`, `CHECK`, `UNIQUE`) for core student entities combined with `JSONB` for flexible structured documents (resume builder sections, status history timelines, structured mentor facts). |
| **Frontend** | React 19 + Vite (code-split via `React.lazy`) | Fast HMR during development, small initial production bundle (`90.76 kB` / `24.27 kB` gzip), lazy-loaded heavy modules (`ProgressHubPage`, `CareerHubPanels`, Recharts). |
| **ATS PDF Export** | Pure-Python PDF 1.4 Writer (`resume_pdf_service.py`) | Zero native binary dependencies (works identically on Windows ARM64, WSL2 ARM64, Linux x86_64, and minimal Docker containers) while generating clean, text-selectable PDFs verified by `pypdf.PdfReader`. |
| **AI Architecture** | Deterministic-First + Modular Optional LLM Adapter | Guarantees `$0` operating cost, sub-100ms latency, zero hallucinated metrics/URLs, and resilient fallback when external LLM APIs are unconfigured or fail. |

---

## 5. Database Design Highlights
- **Strictly Additive Migrations:** Every PlacementPath 2.0 migration (`2685ae4f59b6`, `7b42c9e1a308`, `9e31f4a2b710`, `c8a4f2d19b30`) adds columns/tables without deleting existing student records.
- **Separation of Concerns in Data:**
  - `coding_problem_attempts` preserves complete multi-attempt history per problem (`attempt_number`) without double-counting unique solved problems.
  - `dsa_guidance_logs` stores 6-stage AI Mentor DSA hint requests **separately** from `coding_problem_attempts`, so viewing hints never marks a problem solved.
  - `resume_builder_versions` stores structured JSON resumes + `pending_suggestions` requiring explicit student approval before patching.
  - `applications.status_history` stores an immutable append-only JSONB audit trail of every status transition.

---

## 6. Authentication Flow
1. **Email/Password:** Passwords hashed with Argon2 (`pwdlib`); login verifies hash, checks `is_active`, enforces sliding-window brute-force rate limiting (`20/5m`), and returns an HS256 JWT (`exp = 60 min`).
2. **OAuth 2.0 (Google/GitHub):** Server handles provider redirect using signed `SessionMiddleware` cookie, creates a short-lived hashed one-time code in `oauth_login_codes`, and redirects to frontend where `POST /auth/oauth/exchange` swaps the one-time code for a JWT (never exposing tokens in URL query strings).
3. **Authorization:** `Depends(get_current_user)` guards 147/156 endpoints; every query scopes by `user_id == current_user.id`.

---

## 7. Adaptive Recommendation & Spaced-Repetition Logic
- **Spaced Repetition Intervals:**
  - `solved_after_solution` → reattempt in **1 day**
  - `solved_with_hints` → reattempt in **3 days**
  - `attempted_unable` → **1 day** + prerequisite & easier related problem recommendation
  - `solved_independently` → progressive intervals **7d → 14d → 30d → 60d**
- **Topic Mastery Formula:** `25% Concept Guides + 40% Independent Problem Solving + 20% Difficulty Coverage + 15% Revision Health` → transparent classifications (`Not started`, `Learning`, `Practising`, `Needs revision`, `Demonstrated proficiency`).
- **Daily Plan Generation:** Strictly enforces `available_minutes` (further capped at `<= 45 min` in `light` mode and `<= 30 min` in `exam_period` mode), excludes disabled tracks, prioritizes overdue revisions and weak topics, skips already-completed catalogue items, and preserves completed tasks during Dashboard regeneration.
- **Track-Aware Placement Readiness:** Dynamically re-normalizes active pillar weights to 100% when optional tracks (`dsa`, `development`) are disabled so students are never unfairly penalized.

---

## 8. AI Integration & Fallback Architecture
- **Provider Strategy (`ai_provider_service.py` + `mentor_intelligence_service.py`):**
  - Supports `deterministic_fallback` (default, `$0`), `gemini`, and `openai_compatible` configured exclusively via `backend/.env`.
  - Every turn retrieves **live PostgreSQL intelligence** (never stale chat memory alone), strips PII before outbound calls, enforces a 20s timeout, validates external responses against empty/HTML/corrupt payloads (`_validate_external_ai_reply`), and degrades transparently to deterministic responses on failure.
  - Sensitive actions (Stage 6 DSA solution, applying resume suggestions, adding projects to resumes, external AI resume consent) require explicit student confirmation.

---

## 9. Key Technical Challenges Solved
1. **Product Simplification Without Data Loss:** Restructuring a 15-module app with college/faculty RBAC into a clean 6+2 student mentor platform required auditing every model/route dependency, taking a verified PostgreSQL backup, removing institutional code cleanly, and migrating schemas additively so zero student records broke.
2. **Preventing Double Counting & Metric Inflation:** Solving the same LeetCode problem multiple times across spaced-repetition reviews required separating attempt logs (`coding_problem_attempts`) from unique problem counts and strictly separating manually logged progress from public LeetCode GraphQL syncs.
3. **Cross-Architecture PDF Export:** Avoiding brittle headless-browser or native C library dependencies on Windows 11 ARM64 / WSL2 led to writing a clean pure-Python PDF 1.4 generator (`resume_pdf_service.py`) with word wrapping, multi-page pagination, and exact `xref` tables verified by `pypdf.PdfReader`.
4. **Preventing Prompt Injection & XSS in User-Pasted JDs:** Pasted job descriptions and mentor prompts are treated as untrusted inputs—sanitized via regex/HTML stripping and screened for system-override patterns before deterministic scoring or optional LLM invocation.

---

## 10. Security, Testing & Scalability
- **Security:** Argon2 + HS256 JWT, 100% ORM queries, `user_id` ownership isolation, `%PDF-` magic-byte upload checks, HTTP security headers, URL scheme validation (`http`/`https` only), prompt-injection guards, and zero committed secrets.
- **Testing Strategy:** **76 automated backend tests** (`unittest`) executing against real PostgreSQL 16 inside per-test transactional savepoints (zero test pollution, fast rollback), covering unit logic, security isolation, failure/fallback paths, and a continuous 27-step E2E student journey, paired with ESLint (`0` errors), Vite production builds, and 4-viewport live browser QA.
- **Scalability Considerations:** All 13 measured core endpoints respond in `2.5–100.9 ms` locally on warm requests with indexed PostgreSQL foreign keys and paginated list endpoints (`limit`/`offset`). Scaling horizontally beyond a single backend instance requires moving the in-memory rate limiter to Redis and migrating local disk PDF uploads to encrypted S3/R2 object storage.

---

## 11. Known Limitations
- In-memory sliding-window rate limiter is single-process only (swap to Redis for multi-worker production).
- External LLM providers (Gemini/OpenAI) are configured and fallback-tested via mocks, not live-tested against paid API keys.
- Interview Studio evaluates written text answers deterministically; no automated voice or video evaluation exists.
- Pure-Python PDF export uses WinAnsi Latin-1 Type1 fonts.

---

## 12. Sample Technical Interview Questions & Reference Answers

1. **Q: Why did you build a deterministic intelligence engine first instead of routing every feature directly to an LLM?**
   - *Answer:* Student statistics, daily study-time caps, spaced-repetition intervals, and curated URLs must be 100% accurate and never hallucinated. Computing structured facts deterministically from PostgreSQL gives sub-100ms latency, zero mandatory cost, auditability, and graceful degradation; an optional LLM only enhances natural-language explanation on top of verified facts.
2. **Q: How do you guarantee a student cannot access another student's resume, chat session, or application?**
   - *Answer:* Every protected endpoint injects `current_user` from the verified JWT (`Depends(get_current_user)`) and filters every SQLAlchemy query with `Model.user_id == current_user.id`. Missing or foreign IDs consistently return `404 Not Found` so attackers cannot enumerate valid IDs, verified via automated cross-student isolation tests.
3. **Q: How does your test suite test real PostgreSQL constraints and migrations without polluting or slowing down the database?**
   - *Answer:* Each `unittest` case opens a connection transaction and binds a `SessionLocal` with `join_transaction_mode="create_savepoint"`. Even when FastAPI route handlers call `db.commit()`, SQLAlchemy commits only to the nested savepoint and `tearDown()` rolls back the outer transaction cleanly—giving full PostgreSQL `CHECK`/`UNIQUE`/`JSONB` fidelity across all 76 tests in ~20 seconds.
4. **Q: Why does PlacementPath track 6 granular coding attempt statuses instead of just "Solved"?**
   - *Answer:* Solving a problem after reading the editorial indicates very different retention than solving it independently. Distinguishing `solved_independently`, `solved_with_hints`, `solved_after_solution`, and `attempted_unable` drives realistic spaced-repetition intervals (1d vs 3d vs 7d+) and honest mastery metrics without double-counting reattempts.
5. **Q: What would you change first to take PlacementPath from a 10-student pilot to 10,000 concurrent students?**
   - *Answer:* (1) Move the process-local rate limiter to Redis so multi-worker Uvicorn/Gunicorn pods share limits; (2) migrate uploaded PDF storage from local disk to S3/Cloudflare R2 with presigned URLs; (3) add PgBouncer connection pooling and read-heavy caching for `/dashboard/today` and `/readiness/overview`; (4) add HttpOnly refresh-token rotation and transactional email verification/password reset.
