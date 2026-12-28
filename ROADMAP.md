# PlacementPath — Product & Engineering Roadmap

**Current Branch:** `restructure/v2.0` (branched from `development/v1.1` at tag `v1.1-pre-restructure`)  
**Stack:** React 19 + Vite (Frontend) · Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic (Backend) · PostgreSQL 16 (Database)  
**Last Updated:** December 27, 2026

---

## Foundation (Pre-Phase 1 — Existing V1.0 + V1.1 Auth Base)

| Capability | Status | Notes |
| --- | --- | --- |
| Email/Password Registration & Login (Argon2 + JWT HS256) | Completed | `backend/app/routers/auth.py`, `frontend/src/Auth.jsx` |
| Google & GitHub OAuth Login Foundation | Completed | One-time hashed `OAuthLoginCode` exchange (`oauth.py`) |
| OAuth Account Linking (`oauth_link_intents`) | Partial | DB migration & `GET /settings/connected-accounts` exist; linking flow UI/API pending |
| Dashboard (KPIs, Recharts Weekly Charts, Today's Tasks, Streak, Activity Feed) | Completed | `DashboardPage.jsx`, `daily_task.py`, `activity.py` |
| DSA Problem Tracker | Completed | Full CRUD + automatic `DSACompletion` & activity logging |
| Technical Skills Tracker | Completed | Full CRUD + proficiency bars |
| Learning Roadmap | Completed | Weekly milestones CRUD + progress tracking |
| Job Application Tracker | Completed | Full CRUD + pipeline counts |
| Mock Interviews (Static Question Bank + DB Progress) | Completed | `InterviewsPage.jsx`, `interview.py` |
| Resume & Portfolio (PDF Upload/Download/Preview, Projects, Certifications) | Completed | `ResumePage.jsx`, `portfolio.py` |
| User Settings & Preferences | Completed | `SettingsPage.jsx`, `settings.py` |

---

## Phase-by-Phase Roadmap

### Phase 1: Connected Coding Profiles — **COMPLETED & LIVE-VERIFIED**
- [x] Secure username linking with strict handle validation and ownership enforcement (`user_id == current_user.id`)
- [x] Public LeetCode GraphQL integration with structured error handling (404 not found, 429 rate-limit, 503 upstream outage)
- [x] Server-side sync cooldown (30s per profile) to respect platform rate limits
- [x] Prevention of manual stat fabrication for auto-synced LeetCode profiles
- [x] Explicit linked-username vs. verified-account-ownership distinction (`is_verified`, `verification_label`, UI banner)
- [x] Profile links + manual progress tracking for GeeksforGeeks and HackerRank (no official public stats APIs)
- [x] Student-defined solved-problem goals (`target_solved`) and goal progress visualization
- [x] Reviewed Alembic migration (`47f55594ee2d`) with PostgreSQL `CHECK` constraints
- [x] `CodingProfilesPage.jsx` + `CodingProfilesPage.css` integrated into sidebar navigation & Dashboard activity feed
- [x] Automated backend unit + PostgreSQL transactional integration tests (11 tests), frontend ESLint + Vite production build, and live end-to-end browser verification + UX polish (422 error parsing, auto-sum manual stats, Topbar logout)

---

### Phase 2: Intelligent DSA Analytics — **COMPLETED**
- [x] Topic-wise performance analysis & explainable mastery calculation (using real `dsa_problems` and `dsa_completions`)
- [x] Weak-topic identification with transparent calculation methodology + uncovered core placement topics
- [x] Difficulty-wise performance breakdown (Easy / Medium / Hard) vs. student-defined target difficulty mix
- [x] Weekly (8-week) & monthly (6-month) solving trends and 30-day coding consistency heatmap + streaks
- [x] Spaced repetition / revision scheduling persisted in PostgreSQL (`revision_count`, `last_revised_at`, `next_revision_at`, `confidence_level`) with interactive 1–5 recall rating
- [x] Personalized problem recommendations (unfinished problems, due revisions, and curated classics for weak/uncovered topics with 1-click track)
- [x] Student-defined coding targets persisted in `dsa_targets` (daily/weekly/monthly/total + E/M/H mix) synced with `user_settings.daily_dsa_goal`
- [x] Interactive Recharts visualizations (`WeeklyProgressChart`, `MonthlyDifficultyChart`, `TopicMasteryChart`) in `DsaAnalyticsPage.jsx`
- [x] Reviewed Alembic migration (`49e07ea1a4c3`) + backend PostgreSQL integration tests

---

### Phase 3: AI Placement Preparation Assistant — **COMPLETED**
- [x] Deterministic preparation analytics engine reusing Phase 2 DSA Analytics + Skills + Roadmap + Portfolio + Interviews
- [x] Modular AI provider interface (`GeminiProvider`, `OpenAICompatibleProvider`, `DeterministicFallbackProvider`) with env-only secrets and zero hardcoded keys
- [x] Working zero-cost deterministic fallback when no AI provider key is configured or when an external LLM call fails
- [x] Personalized AI Mentor Chat with PostgreSQL-persisted sessions/messages (`ai_chat_sessions`, `ai_chat_messages`), user isolation, suggested prompts, and sliding-window rate limiting
- [x] Intelligent Daily Study Planner with 1-click "Add all to Today's Tasks" persistence
- [x] Role-based Skill Gap Analysis with alias normalization, real official documentation links, practice tasks, and 1-click "Track skill"
- [x] Dynamic Learning Roadmap Generator with 1-click "Save to Learning Roadmap" (duplicate-safe) + Phase 2-powered Intelligent DSA Recommendations (excluding mastered topics)
- [x] Reviewed Alembic migration (`b7238f3e97c9`), automated PostgreSQL integration tests (20/20 passing), frontend ESLint (0 errors) + Vite build, and live browser verification

---

### Phase 4: Smart Resume Analyzer — **COMPLETED**
- [x] Reuses existing secure PDF resume storage (`POST /portfolio/resume`, `~/.placementpath/resumes`)
- [x] Pure-Python PDF text extraction (`pypdf`) with scanned/empty/encrypted PDF validation
- [x] Automatic extraction of technical skills (boundary-safe canonical taxonomy), Education, Experience, Projects, Certifications, GitHub/LinkedIn links, quantified metrics, and engineering action verbs
- [x] Target job description comparison with deterministic skill & domain keyword matching
- [x] Explainable weighted compatibility score (`45% Skill Match + 20% Keywords + 20% Structure + 15% Impact`) with explicit non-ATS disclaimer
- [x] Prioritized resume improvement suggestions (deterministic + optional modular AI presentation tips without fabricating experience)
- [x] Missing-skill learning recommendations integrated 1-click with Skills Tracker (`/resume-analyzer/apply-skill`) and Learning Roadmap (`/resume-analyzer/apply-roadmap-task`)
- [x] Persisted version history (`resume_analyses` JSONB table, reviewed Alembic migration `1da484fd4ea4`) + side-by-side version comparison (`GET /resume-analyzer/compare`) + Recharts breakdown & score trend charts
- [x] Automated PostgreSQL integration tests (25/25 passing), frontend ESLint (0 errors) + Vite build, and live browser verification

---

### Phase 5: AI Interview Preparation — **COMPLETED**
- [x] Expanded role-based technical & behavioral question bank covering Java, DSA, DBMS, OS, Computer Networks, OOP, and Behavioral/HR (25 curated questions with concept rubrics and model answers)
- [x] Structured mock interview session workflow persisted in PostgreSQL (`mock_interview_sessions`, `mock_interview_answers`, reviewed Alembic migration `49863249564f`)
- [x] Deterministic 3-part rubric answer evaluation (`55% Key Concept Coverage + 25% Clarity & Structure + 20% Technical Depth & Examples`) with optional modular AI coaching hook and zero-cost fallback
- [x] Instant per-answer score breakdown, matched/missed concept chips, personalized improvement tips, revealable model reference answers, and final session summary
- [x] Interview history & domain analytics (`InterviewScoreTrendChart`, `InterviewCategoryChart`, session replay & delete) while 100% preserving the existing Study Question Bank & `/interviews/progress` checklist
- [x] Automated PostgreSQL integration tests (29/29 passing), frontend ESLint (0 errors) + Vite build, and live browser verification

---

### Phase 6: Job and Internship Discovery — **COMPLETED & LIVE-VERIFIED**
- [x] Permitted public job API adapters (`RemotivePublicProvider`, `ArbeitnowPublicProvider`, optional credential-gated `AdzunaIndiaProvider`) with zero scraping of restricted sites and zero fabricated vacancies
- [x] Manual Official Listing Import workflow for verified company career portals and campus placement drives with SHA-256 duplicate detection (`409 Conflict`) and strict user isolation
- [x] Explainable compatibility scoring combining Skills Tracker + latest Resume Analysis (`extracted_skills`) + Target Role (`60% Skill Overlap + 25% Role Alignment + 15% Fresher/India Eligibility Fit`)
- [x] Multi-criteria filters (keyword, role, type, experience level, work mode, location, skill, disclosed stipend/salary, saved-only, and expired deadline toggle) + clear source attribution & sync timestamps
- [x] Saved opportunities, application deadline & expired badges, direct official application links, and 1-click integrations with Job Application Tracker (`POST /jobs/{id}/track-application`), Skills Tracker, and Learning Roadmap
- [x] Reviewed Alembic migration (`365bdd53e69b`), automated PostgreSQL integration tests (35/35 passing), frontend ESLint (0 errors) + Vite production build, and live browser verification

---

### Phase 7: Placement Readiness Dashboard — **COMPLETED & LIVE-VERIFIED**
- [x] Unified explainable Placement Readiness Score combining 7 real-data pillars (`25% DSA + 15% Technical Skills + 15% Coding Consistency + 15% Interview Preparation + 15% Resume Readiness + 10% Project Portfolio + 5% Application Activity`)
- [x] Transparent per-pillar formula explanations, real metric chips, and explicit non-predictive disclaimer
- [x] Persisted daily snapshots (`readiness_snapshots`, reviewed Alembic migration `c48c7f0759fc`) with longitudinal trend chart & delta tracking
- [x] Target-role preview selector, Recharts `ReadinessPillarChart` & `ReadinessTrendChart`, and prioritized next-best-step recommendations with 1-click module navigation
- [x] Automated PostgreSQL integration tests (39/39 passing), frontend ESLint (0 errors) + Vite build, and live browser verification

---

### Phase 8: College-Level Platform — **COMPLETED & LIVE-VERIFIED**
- [x] Role-based access control (`student`, `faculty`, `admin`) enforced server-side with zero public admin signup + safe operator CLI (`backend/scripts/promote_admin.py`)
- [x] Multi-tenant college isolation (`colleges`, `departments`, `academic_batches`, `sections`, `student_enrollments`, `faculty_assignments`, `faculty_assigned_tasks`, `student_task_completions`, `audit_logs`; reviewed Alembic migration `0f78513ddeff`)
- [x] Faculty Dashboard: authorized batch/section analytics, Readiness Distribution, DSA Topic & Skill Gap charts, support-needed alerts, faculty-assigned DSA/milestone tasks with completion tracking, and CSV formula-safe Student & Batch exports
- [x] Admin Console: manage departments, batches, sections, enrollments, authorized roles, explicit faculty batch/section permissions, and immutable audit logs
- [x] Student College Workspace: enrollment details, explicit `share_progress_with_faculty` privacy consent toggle (private resumes, AI chats, and mock transcripts never shared), and task completion controls
- [x] Automated RBAC/privacy/isolation tests (41/41 passing), frontend ESLint (0 errors) + Vite build, and 3-role live browser verification (`Admin` → `Faculty` → `Student`)

---

### Phase 9: Production Readiness — **COMPLETED & VERIFIED**
- [x] HTTP security headers middleware, production HTTPS cookie & HSTS configuration, auth brute-force rate limiting, deactivated account blocking, and `%PDF-` magic-byte upload verification
- [x] Structured request latency logging + `/health` & `/health/ready` (PostgreSQL connectivity probe) + backwards-compatible API pagination (`limit`/`offset`)
- [x] Repo-wide ESLint cleanup (**0 errors, 0 warnings** across all frontend files), dependency consolidation into `frontend/package.json`, and `React.lazy` + Rollup `manualChunks` code-splitting (main app bundle reduced `520 kB` → `66.86 kB`)
- [x] Multi-arch (`linux/arm64` + `linux/amd64`) `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, and GitHub Actions CI (`.github/workflows/ci.yml`)
- [x] Full automated test suite (**46/46 passing**), responsive desktop & mobile (`390×844`) live browser QA, and repository/history secret scan
- [x] Complete documentation suite: `README.md`, `ROADMAP.md`, `DEVELOPMENT_LOG.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md`, `SECURITY.md`, and `INTERVIEW_GUIDE.md`

---

## PlacementPath 2.0 — Product Restructuring (`restructure/v2.0`)

| Phase | Scope | Status |
| --- | --- | --- |
| 2.0 Phase 1 | Audit & Architecture Plan (`PLACEMENTPATH_2_0_ARCHITECTURE_PLAN.md`) | Completed & Approved |
| 2.0 Phase 2 | Simplification: student-only platform, 6+2 collapsible sidebar, consolidated hub pages, college/faculty removal, DB backup verified | Completed, Live-Verified & Approved (`e5d8042`) |
| 2.0 Phase 3 | Personalised 5-Step Onboarding Wizard, Action-Oriented Daily Preparation Command Centre (above the fold), curated external resource URLs, weekly charts moved to My Progress, backend health moved to Settings | Completed, Live-Verified & Approved (`a13b63d`, `5d81f6d`) |
| 2.0 Phase 4 | Unified 6-Track My Preparation (17-topic DSA progression + 55 curated LeetCode/HackerRank/GFG problems, 14 Aptitude, 8 Development + Milestones, 10 AI & Tech, 4 Core CS, 6 Communication + Practice Log), Granular Coding Attempt & Spaced Repetition Engine, Redesigned My Progress, Bi-Directional Dashboard Sync & Phase 5 AI Mentor Context | Completed, Live-Verified & Approved (`52e8566`) |
| 2.0 Phase 5 | AI Mentor & Central Intelligence: Unified Student Intelligence Engine, Intelligent Daily Planner (Standard/Light/Exam Period modes with completed-task preservation & per-task explanations), Transparent Adaptive Recommendations, Structured Context-Aware AI Mentor Chat (Recorded Facts vs Recommendations, Action Links, Session Memory, Prompt-Injection Defense), 6-Stage Progressive Guided DSA Coach (Stage 6 confirmation gate, isolated from verified attempts), Honest Weekly Performance Review, Provider-Independent AI Layer (Deterministic + optional Gemini/OpenAI with validation & fallback) & Dashboard Intelligence Card | Completed, Live-Verified & Approved (`49b3664`) |
| 2.0 Phase 6 | Career Preparation Consolidation: Unified Career Profile & Inline Editor, ATS Resume Builder (3 templates, section ordering, versioning, real pure-Python PDF export, explicit suggestion approval), Sanitized Deterministic JD Matcher, Development Milestone → Portfolio → Confirmed Resume Integration, 11-Domain Interview Practice Studio with Reattempt Queue, 9-Status Application Tracker with Status History & Duplicate Prevention, Honest Company-Specific Prep Planner, Track-Aware Placement Readiness, AI Mentor Career Q&A & Compact Dashboard Career Pulse | Completed, Live-Verified & Approved (`c97d2a8`) |
| 2.0 Phase 7 | Full End-to-End Verification & Final 2.0 Release Prep: Full platform/security/latency audit, CI & version updates (`2.0.0`), dead-code cleanup, 27-step E2E regression test (**76/76** backend tests passing), 0-error ESLint & production build, 4-viewport live browser QA (`1440×900`, `1280×720`, `768×1024`, `390×844`), complete 2.0 documentation suite (`README.md`, `CHANGELOG.md`, `PROJECT_EXPLANATION.md`, `PILOT_PLAN.md`, `DEPLOYMENT.md`, `SECURITY.md`) | Completed & Verified (Awaiting Final Release Approval) |
