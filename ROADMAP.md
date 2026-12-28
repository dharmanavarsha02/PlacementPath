# PlacementPath — Product & Engineering Roadmap

**Current Branch:** `development/v1.1`  
**Stack:** React 19 + Vite (Frontend) · Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic (Backend) · PostgreSQL 16 (Database)  
**Last Updated:** December 26, 2026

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

### Phase 7: Placement Readiness Dashboard — **NEXT (Not Started)**
- [ ] Unified explainable Placement Readiness Score combining DSA, Skills, Consistency, Interviews, Resume, Portfolio, and Applications
- [ ] Transparent formula breakdown and factor weights (explicitly framed as a preparation indicator, not a placement guarantee)
- [ ] Actionable next-best-step recommendations

---

### Phase 8: College-Level Platform — **Not Started** *(Post-student platform stabilization)*
- [ ] Role-based access control (`student`, `faculty`, `admin`)
- [ ] Privacy-aware consent/authorization boundaries for faculty views
- [ ] Batch-wise preparation analytics & aggregated placement reports
- [ ] Faculty dashboard

---

### Phase 9: Production Readiness — **Not Started**
- [ ] API rate limiting across auth and external-sync endpoints
- [ ] Database indexing audit & query performance tuning
- [ ] Comprehensive backend (`pytest`/`unittest`) and frontend test suite
- [ ] Resolve pre-existing frontend ESLint `react-hooks/set-state-in-effect` warnings & consolidate `package.json` dependencies
- [ ] Structured logging, error handling, and accessibility audit
- [ ] Multi-arch / ARM64-compatible Docker configuration
- [ ] GitHub Actions CI/CD pipeline
- [ ] Root `README.md`, architecture diagrams, deployment guide, and OpenAPI documentation
