# PlacementPath — Technical Interview Preparation Guide

Use this guide to confidently explain **PlacementPath** during software developer / SDE intern and full-time interviews. Everything listed here reflects real code, migrations, algorithms, and bugs you actually solved in this repository.

---

## 1. Elevator Pitches

### 60-Second Pitch (Resume Screening / HR / Hiring Manager)
> "PlacementPath is a full-stack placement preparation and college placement-analytics platform I built using React, FastAPI, SQLAlchemy, Alembic, and PostgreSQL. Unlike static checklists, it connects real LeetCode profiles, runs a spaced-repetition DSA analytics engine, extracts and scores PDF resumes against job descriptions with version comparison, conducts rubric-scored mock interviews across core CS domains, matches students with permitted public job feeds, and computes an explainable 7-pillar Placement Readiness Score. I also architected a multi-tenant, privacy-aware College Management module with RBAC for Students, Faculty Coordinators, and Administrators, backed by 46 automated PostgreSQL integration tests, Docker multi-arch containers, and GitHub Actions CI."

### 3-Minute Deep-Dive Structure (Technical Round)
1. **Problem:** CS students juggle scattered spreadsheets, LeetCode profiles, unverified resume tips, and ad-hoc mock prep, while college placement cells lack privacy-safe visibility into batch preparation gaps.
2. **Architecture:** Clean separation of React 19 SPA (code-split to `66.86 kB` initial bundle) → FastAPI layered routers/services/schemas → PostgreSQL 16 with 25+ normalized tables & JSONB fields managed via Alembic migrations.
3. **Deterministic-First AI Design:** Core scoring engines (DSA mastery, resume skill/keyword matching, mock interview rubric, job compatibility, readiness score) are 100% deterministic and auditable, while an optional modular `AIProvider` strategy pattern cleanly plugs in Gemini or OpenAI with automatic zero-cost fallback.
4. **Security & Multi-Tenancy:** Argon2 + HS256 JWT + OAuth 2.0, role- and section-scoped RBAC, student privacy opt-out consent, zero leakage of private resumes/chats, CSV formula-injection neutralization, rate limiting, and immutable audit logs.
5. **Engineering Rigor:** Transactional PostgreSQL savepoint test suite (`46/46` tests), zero ESLint errors across the whole repo, live browser E2E verification, ARM64-compatible Docker Compose, and GitHub Actions CI.

---

## 2. Core Algorithms & Engineering Highlights to Explain

### A. Spaced Repetition & Topic Mastery (Phase 2 — `dsa_analytics_service.py`)
- **Spaced repetition curve:** Fixed interval progression `[1, 3, 7, 14, 30, 60]` days. Self-assessed recall ratings `1–2` reset/shorten the interval (`1` or `3` days), `3` holds steady, and `4–5` advances the step.
- **Topic mastery formula:** Combines completion ratio (`solved / tracked`), medium/hard exposure, and revision retention so solving 2 Easy array problems doesn't falsely mark "Arrays" as mastered.

### B. Boundary-Safe Resume Skill Extraction (Phase 4 — `resume_analyzer_service.py`)
- **Problem:** Naive substring search matches `"Java"` inside `"JavaScript"`, `"C"` inside `"CSS"`, or `"Go"` inside `"Google"`. Standard `\b` word boundaries break on symbols like `"C++"`, `"C#"`, or `"Node.js"`.
- **Solution:** Custom lookaround regex `(?<![A-Za-z0-9+#.])alias(?![A-Za-z0-9+#])` against a canonical skill taxonomy, plus SHA-256 hashing of the PDF bytes so version comparisons accurately distinguish "same PDF vs. new JD" from "revised PDF".

### C. Explainable Multi-Pillar Scoring (Phases 4, 5, 6, 7)
- **Resume Score:** `45% Skill Match + 20% Keywords + 20% Structure + 15% Impact` (explicitly non-ATS).
- **Mock Interview Rubric:** `55% Key Concept Coverage (alias-backed ConceptSpec) + 25% Clarity & Structure (with non-answer detection) + 20% Technical Depth & Examples`. Model answers are hidden server-side until submitted or session completes.
- **Job Compatibility:** `60% Skill Overlap (Skills Tracker + Resume Analysis) + 25% Role Alignment + 15% India/Fresher Eligibility Fit`, with SHA-256 deduplication across public feeds and private user imports (`owner_user_id IS NULL` vs owned).
- **Placement Readiness Score:** `25% DSA + 15% Skills + 15% Consistency + 15% Interviews + 15% Resume + 10% Portfolio + 5% Applications`, upserting 1 daily snapshot per `(user_id, snapshot_date)` in `readiness_snapshots`.

### D. Privacy-Aware Multi-Tenant RBAC (Phase 8 — `college_service.py`)
- **Three layers of defense:**
  1. Role guard (`require_college_role("faculty", "admin")`)
  2. Tenant guard (`record.college_id == actor.college_id`)
  3. Scope & consent guard (`faculty_assignments` matching `(batch_id, section_id)` AND `student_enrollments.share_progress_with_faculty == True`)
- **Zero-leak DTOs:** `FacultyStudentProgressRow` and CSV exports structurally omit resume paths, AI chat text, interview answers, and private notes.

---

## 3. Real Bugs You Diagnosed & Solved (Great Behavioral / STAR Stories!)

1. **Section-Scoped Faculty RBAC Bug (Caught During Live E2E Verification):**
   - *Situation:* After granting a faculty coordinator access strictly to `Section A only` of `B.Tech CSE 2027`, assigning a task from the UI returned `403 Forbidden`.
   - *Root Cause:* The backend RBAC correctly blocked a batch-wide task (`section_id=null`) from a section-scoped coordinator, while the frontend dropdown had deduplicated by `batch_id` and dropped `section_id`.
   - *Fix:* Keyed the dropdown by composite scope `{batch_id}:{section_id}` so both filter queries and task assignments transmit exact authorized scope.
2. **Duplicate Skill Tag Distortion on Manual Job Import (Caught by Automated Test):**
   - *Situation:* Importing a listing with explicit `["Python", "FastAPI", "Docker", "Kubernetes"]` produced 5 skills instead of 4 (`"Docker"` AND `"Docker & Linux"`), skewing the denominator from 75% to 80%.
   - *Fix:* Preserved explicit skills verbatim and skipped auto-extracted canonical tags that overlap with already-provided tags.
3. **Frontend Bundle Size & Legacy React 19 Lint Cleanup:**
   - *Situation:* As the app grew to 16 pages, Vite warned that `index.js` exceeded 520 kB and legacy files triggered `react-hooks/set-state-in-effect`.
   - *Fix:* Implemented `React.lazy`/`Suspense` route splitting + Rollup `manualChunks` (`vendor-react`, `vendor-charts`, `vendor-icons`), cutting the initial app chunk by **87%** (`520 kB` → `66.86 kB`), and eliminated all ESLint errors (`0 errors, 0 warnings`).
4. **PostgreSQL Transactional Savepoint Testing:**
   - Instead of mocking SQLAlchemy or using SQLite (which lacks `JSONB` and PostgreSQL `CHECK` behavior), every integration test wraps real PostgreSQL 16 in `connection.begin()` + `Session(join_transaction_mode="create_savepoint")` and rolls back in `tearDown()`. This caught real constraint bugs like invalid `Skill.status` values immediately.

---

## 4. Likely Technical Interview Questions & Crisp Answers

1. **Q: Why did you choose PostgreSQL with `JSONB` instead of MongoDB?**  
   *A:* Most entities (users, enrollments, RBAC assignments, DSA problems, audit logs) have strict relational integrity, foreign-key cascades, and `CHECK`/`UNIQUE` constraints where PostgreSQL excels, while semi-structured lists (extracted resume skills, interview concept rubrics, audit details) fit cleanly in PostgreSQL `JSONB` columns without managing two separate databases.
2. **Q: How do you prevent N+1 queries in SQLAlchemy?**  
   *A:* By using `selectinload(...)` on relationships (such as `MockInterviewSession.answers`, `StudentEnrollment.student/batch/section`, and `FacultyAssignedTask.completions`) and batching lookups into dictionary maps keyed by ID before serializing responses.
3. **Q: Why hide `reference_answer` on the backend instead of just hiding it in React state?**  
   *A:* Client-side hiding can be bypassed in DevTools' Network tab. Returning `None` from the FastAPI serializer until `answered_at is not None` enforces integrity server-side.
4. **Q: How do you prevent CSV injection in faculty reports?**  
   *A:* Any exported string beginning with `=`, `+`, `-`, `@`, `\t`, or `\r` is prefixed with a single quote (`'`) so Excel/Sheets treats it as literal text rather than an executable formula.
5. **Q: How does your AI Assistant stay usable when API keys aren't configured or Gemini hits rate limits?**  
   *A:* Strategy pattern (`AIProvider` ABC). Deterministic engines compute all facts/scores first; the AI layer only enhances narrative explanation and catches any HTTP/timeout/quota error to fall back gracefully to `DeterministicFallbackProvider`.
6. **Q: How would you scale PlacementPath from 1 college pilot (200 students) to 50 colleges (50,000 students)?**  
   *A:* Move the in-memory rate limiter to Redis, migrate local PDF resume storage to S3/R2 with presigned URLs, cache readiness/faculty batch aggregates in Redis or materialized snapshots updated asynchronously via Celery/Dramatiq workers, add PgBouncer connection pooling, and deploy stateless backend replicas behind a TLS load balancer.
