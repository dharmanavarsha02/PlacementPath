# PlacementPath — Engineering Development Log

This document records architectural decisions, implementation details, database migrations, test verification, and interview study notes as PlacementPath evolves phase by phase.

---

## Session 1 — Repository Audit, Environment Recovery & Phase 1 (Connected Coding Profiles)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Initial Audit & Environment Diagnosis
- **WSL2 / Ubuntu Status:** Checked Windows services (`WSLService`, `vmcompute`, `hns` running) and verified `wsl -l -v` showed Ubuntu in `Stopped` state (the earlier `wsl --shutdown` had completed). Booting Ubuntu via `wsl -d Ubuntu` succeeded cleanly with PostgreSQL 16 active on port 5432 and `backend/.venv` (Python 3.12.3) intact. No destructive resets or reinstalls were needed.
- **Database Migration Verification:** `alembic current` confirmed `2147333e20c7` (`add_coding_profiles_table`) was already applied in PostgreSQL.
- **Pre-existing Issues Identified (kept scoped so working code is preserved):**
  - `frontend/src/CodingProfilesPage.jsx` and `CodingProfilesPage.css` were empty placeholder files not wired into navigation.
  - `backend/app/models/__init__.py` imported `CodingProfile` after `__all__`.
  - Root `package.json` holds `lucide-react` and `recharts` while `frontend/package.json` holds React/Vite.
  - 6 pre-existing ESLint `react-hooks/set-state-in-effect` errors exist in earlier pages (`App.jsx`, `ApplicationsPage.jsx`, `Auth.jsx`, `DsaPage.jsx`, `InterviewsPage.jsx`, `ResumePage.jsx`), queued for cleanup in Phase 9.
  - `frontend/src/pages.jsx` is an unused legacy monolithic file from V1.0.

---

### 2. Features Implemented (Phase 1: Connected Coding Profiles)
1. **Hardened Coding Profile Data Model & Constraints**
   - Extended `coding_profiles` with student-defined goals (`target_solved`), sync mode (`auto_public` vs `manual`), explicit ownership verification flag (`is_verified`, defaulting to `false`), sync lifecycle fields (`last_sync_status`, `last_sync_error`, `updated_at`), and PostgreSQL `CHECK` constraints for non-negative counts, valid platforms, and goal ranges.
   - Added SQLAlchemy `coding_profiles` relationship on `User` and cleaned up `app/models/__init__.py`.
2. **Permitted Platform Integration & Anti-Fabrication Rules**
   - **LeetCode (`auto_public`):** Uses LeetCode's public GraphQL endpoint (`https://leetcode.com/graphql`) to fetch `matchedUser.submitStats.acSubmissionNum` (`All`, `Easy`, `Medium`, `Hard`). Distinguishes HTTP 429 rate limits, network timeouts, invalid usernames (404), and upstream failures (503). Preserves last-known-good statistics if a subsequent refresh fails. Blocks manual edits to LeetCode solved counts so statistics are never fabricated.
   - **GeeksforGeeks & HackerRank (`manual`):** Because neither platform offers an official unauthenticated public developer API for individual problem counts, PlacementPath does not scrape or bypass restrictions. Instead, it links verified-format public profile URLs and provides transparent manual difficulty/total progress tracking with automatic sum calculation and consistency validation (`total_solved >= easy + medium + hard`).
   - **Rate-Limit Protection:** Added a 30-second server-side per-profile sync cooldown returning HTTP 429 with a `Retry-After` header.
   - **Ownership Transparency:** Clearly labels self-declared handles as `Linked username (unverified ownership)` (`is_verified = false`) to separate public username linking from OAuth-verified account ownership.
3. **Frontend Coding Profiles Page & Workspace Integration**
   - Built `CodingProfilesPage.jsx` and `CodingProfilesPage.css` matching PlacementPath's SaaS design language (including dark mode support and responsive breakpoints).
   - Displays combined KPI cards, transparency notice banner, per-platform profile cards with Easy/Medium/Hard breakdown, proportional difficulty distribution bar, student-defined goal progress bar, sync timestamps, refresh loading indicators, inline sync warnings, and connect/edit/disconnect modals.
   - Integrated `Coding Profiles` into the sidebar navigation (`components.jsx`), `App.jsx` page router, `services/api.js` (with configurable timeout for external sync calls), and Dashboard recent activity labels (`coding-profile-synced`).

---

### 3. Files Created & Modified

**Created:**
- `backend/app/services/coding_platform_service.py` — Platform capability registry (`leetcode`, `geeksforgeeks`, `hackerrank`) and safe URL builder.
- `backend/alembic/versions/47f55594ee2d_extend_coding_profiles_with_goals_sync_.py` — Reviewed Alembic migration adding goal/sync metadata columns, `sync_mode` backfill, and PostgreSQL `CHECK` constraints.
- `backend/tests/test_coding_profiles.py` — Transactional PostgreSQL integration tests for all Coding Profiles endpoints.
- `backend/tests/test_leetcode_service.py` — Unit tests for LeetCode GraphQL parsing, timeouts, 429 rate limits, and error handling.
- `ROADMAP.md` — Master 9-phase product roadmap with real completion tracking.
- `DEVELOPMENT_LOG.md` — This engineering log.

**Modified:**
- `backend/app/models/coding_profile.py` — Added columns, `CHECK` constraints, and `User` relationship.
- `backend/app/models/user.py` — Added `coding_profiles` relationship.
- `backend/app/models/__init__.py` — Registered `CodingProfile` cleanly inside `__all__`.
- `backend/app/services/leetcode_service.py` — Structured exception hierarchy, handle regex validation, polite headers, timeout & 429 handling.
- `backend/app/schemas/coding_profile.py` — Strict handle regex, manual-vs-auto validation, enriched response and summary schemas.
- `backend/app/routers/coding_profile.py` — Added `/summary`, `/{profile_id}/sync`, `PATCH /{profile_id}`, cooldown enforcement, ownership checks, and activity logging.
- `frontend/src/CodingProfilesPage.jsx` — Full Coding Profiles UI with connect/edit/sync/disconnect flows.
- `frontend/src/CodingProfilesPage.css` — Responsive light/dark SaaS styles.
- `frontend/src/services/api.js` — Added `timeoutMs` option and 6 coding-profile API client functions.
- `frontend/src/components.jsx` — Added `Coding Profiles` sidebar item.
- `frontend/src/App.jsx` — Mounted `CodingProfilesPage` in workspace routing.
- `frontend/src/DashboardPage.jsx` — Added `coding-profile-synced` icon/label mapping in Recent Activity.

---

### 4. API Endpoints (Phase 1)

All endpoints require `Authorization: Bearer <jwt>` and enforce strict `user_id == current_user.id` ownership.

| Method | Path | Purpose | Status Codes |
| --- | --- | --- | --- |
| `GET` | `/coding-profiles/` | List all connected profiles for the authenticated student | `200`, `401` |
| `GET` | `/coding-profiles/summary` | Connected profiles + aggregated stats + platform capability metadata | `200`, `401` |
| `POST` | `/coding-profiles/connect` | Link a platform (auto-syncs LeetCode; optional initial counts for manual platforms) | `201`, `404`, `409`, `422`, `429`, `503` |
| `POST` | `/coding-profiles/{profile_id}/sync` | Refresh public LeetCode stats (30s cooldown enforced) | `200`, `400`, `404`, `429`, `503` |
| `PATCH` | `/coding-profiles/{profile_id}` | Update goal, username (auto re-syncs LeetCode), or manual counts (GFG/HackerRank only) | `200`, `400`, `404`, `422`, `429`, `503` |
| `DELETE` | `/coding-profiles/{profile_id}` | Disconnect a coding profile | `200`, `404` |

---

### 5. Database Changes
- Applied migration `47f55594ee2d` (parent: `2147333e20c7`) via `alembic upgrade head`:
  - Columns added to `coding_profiles`: `target_solved`, `sync_mode`, `is_verified`, `last_sync_status`, `last_sync_error`, `updated_at`.
  - Data migration: sets `sync_mode = 'manual'` for any pre-existing `geeksforgeeks` or `hackerrank` rows.
  - Added 9 PostgreSQL `CHECK` constraints (`platform`, non-blank `username`, `sync_mode`, `last_sync_status`, non-negative solved counts, `target_solved BETWEEN 1 AND 10000`).

---

### 6. Key Architecture Decisions
- **Transactional Savepoint Testing against Real PostgreSQL:** Instead of using SQLite mocks that hide PostgreSQL constraint behavior, `test_coding_profiles.py` wraps each test in an outer PostgreSQL transaction with `join_transaction_mode="create_savepoint"`, exercising real PostgreSQL `CHECK` and `UNIQUE` constraints while rolling back 100% of test data automatically.
- **Preserve-on-Failure Sync Strategy:** If LeetCode is temporarily unreachable or rate-limits a refresh, previously stored solved counts remain intact while `last_sync_status="failed"` and `last_sync_error` are persisted so the UI can warn the student transparently.
- **No Unofficial Scraping:** GeeksforGeeks and HackerRank are modeled as first-class `manual` platforms via a capability registry (`coding_platform_service.py`), making it trivial to enable auto-sync later if an official API becomes available.

---

### 7. Testing Results
- **Live LeetCode GraphQL smoke test (WSL):** Verified real connectivity (`matchedUser` returned real Easy/Medium/Hard/All counts).
- **Backend tests (`unittest` in WSL `.venv`):** 11/11 passing (`test_coding_profiles.py` + `test_leetcode_service.py`).
- **Frontend ESLint (modified/new files):** 0 errors, 0 warnings on `CodingProfilesPage.jsx`, `components.jsx`, `services/api.js`, `DashboardPage.jsx`.
- **Frontend Production Build (`npm run build`):** Passed cleanly (`vite build` succeeded in ~7s).

---

### 8. Known Limitations & Pending Tasks
- Linked usernames are currently self-declared (`is_verified = false`); future ownership verification (e.g., bio token challenge or OAuth if supported) is not yet implemented.
- Live browser visual inspection of `CodingProfilesPage` was not run during this turn because servers were not started as background daemons; next step is either live verification or proceeding to Phase 2 (Intelligent DSA Analytics).
- Pre-existing ESLint warnings in 6 older frontend files remain untouched until Phase 9 cleanup.

---

### 9. Technical Concepts to Study & Interview Q&A

**Core Concepts to Review:**
1. **GraphQL vs. REST:** Why LeetCode exposes a single `/graphql` endpoint where clients specify exact fields (`submitStats.acSubmissionNum`), preventing over-fetching.
2. **Database Integrity Layers:** Defense in depth — validating in Frontend (UX), Pydantic schemas (API boundary), and PostgreSQL `CHECK` / `UNIQUE` constraints (storage guarantee).
3. **Savepoint Rollback Testing:** How SQLAlchemy `create_savepoint` allows testing endpoints that call `db.commit()` without polluting a real PostgreSQL database.
4. **External API Resilience:** Handling timeouts, HTTP 429 (`Retry-After`), partial failures, and preserving last-known-good state instead of overwriting good data with nulls.
5. **IDOR Prevention (Insecure Direct Object Reference):** Always filtering by both `CodingProfile.id == profile_id` AND `CodingProfile.user_id == current_user.id`.

**Potential Interview Questions & Model Answers:**
- **Q: How did you prevent users from modifying another student's coding profile?**  
  *A:* Every mutating and syncing endpoint uses a shared `get_owned_profile(db, profile_id, current_user.id)` helper that filters on both primary key and `user_id` extracted from the verified JWT, returning `404` if no matching row belongs to the caller (which also avoids leaking whether another user's profile ID exists).
- **Q: Why didn't you scrape GeeksforGeeks or HackerRank for automated stats?**  
  *A:* Scraping undocumented HTML or internal endpoints is fragile and can violate platform terms of service. Instead, I designed a platform capability registry (`sync_mode`: `auto_public` vs. `manual`) that uses LeetCode's public GraphQL endpoint with rate-limit cooldowns while offering transparent profile linking and manual tracking for platforms without official public APIs.
- **Q: How do you protect external third-party APIs from abuse by your users?**  
  *A:* We enforce a 30-second per-profile server-side cooldown using `last_synced` in UTC, return HTTP `429` with a `Retry-After` header, set a strict 15-second `httpx` timeout, and propagate upstream 429s gracefully while retaining previously saved stats.


---

## Session 2 — Phase 1 Live Browser Verification & Phase 2 (Intelligent DSA Analytics)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Phase 1 Live End-to-End Browser Verification & Fixes
- Started PostgreSQL 16 (WSL), FastAPI (`uvicorn` on `http://localhost:8000`), and Vite (`http://localhost:5173`).
- Verified every Phase 1 workflow live in the browser:
  - Registration/Login + Dashboard health indicator (`Backend connected`).
  - LeetCode username linking (`leetcode` -> normalized `@LeetCode`) with real live GraphQL stats (`47` solved: `13E / 23M / 11H`), goal tracking (`100` -> `200`, `47%` -> `24%`), and 30-second cooldown rate-limit (`HTTP 429` toast while preserving saved stats).
  - Manual GeeksforGeeks tracking (`demo_gfg_user`: `10E / 8M / 2H` auto-summed to `20`, updated to `25` / `50%`).
  - Clean disconnect of both profiles back to empty state with zero JS console errors.
- **UX Bugs Found & Fixed During Live Testing:**
  1. **`frontend/src/services/api.js`:** FastAPI/Pydantic 422 validation responses return `detail` as an array of field errors; updated `apiRequest` to extract the human-readable validation message instead of showing `"API request failed with status 422"`.
  2. **`frontend/src/CodingProfilesPage.jsx`:** In `EditProfileDialog`, editing Easy/Medium/Hard counts now automatically keeps `Total solved` synchronized unless the student explicitly enters a higher custom total.
  3. **`frontend/src/components.jsx` & `frontend/src/App.jsx`:** Moved the orphaned standalone Logout bar cleanly into the Topbar (profile popover + compact Topbar logout icon), eliminating wasted top spacing on every page.

---

### 2. Features Implemented (Phase 2: Intelligent DSA Analytics)
1. **Database Schema & Reviewed Migration (`49e07ea1a4c3`)**
   - Added `dsa_targets` table (`daily_target`, `weekly_target`, `monthly_target`, `total_target`, `target_easy_pct`, `target_medium_pct`, `target_hard_pct`) with 8 PostgreSQL `CHECK` constraints (including `target_easy_pct + target_medium_pct + target_hard_pct = 100`).
   - Extended `dsa_problems` with spaced repetition columns (`revision_count`, `last_revised_at`, `next_revision_at` indexed, `confidence_level`) and 2 `CHECK` constraints.
   - Updated `POST /dsa` / `PUT /dsa/{id}` completion handler (`backend/app/routers/dsa.py`) to initialize `next_revision_at` automatically when a problem is newly solved (Easy: +7d, Medium: +3d, Hard: +2d).
2. **Deterministic Analytics Engine (`backend/app/services/dsa_analytics_service.py`)**
   - **Topic Mastery Score (0–100):** `50% × (Solved / Tracked) + 30% × Difficulty Depth + 20% × min(1, Solved / 5)` with bands (`Strong >= 75`, `Developing 45–74`, `Weak < 45`).
   - **Weak-Topic Detection:** Flags topics with `mastery < 60`, `revision share > 35%`, or `attempted > solved`, outputs human-readable reasons and recommended actions, and lists untouched core placement topics.
   - **Difficulty Balance vs. Target Mix:** Compares actual Easy/Medium/Hard solved percentages against student-defined target ratios.
   - **Weekly (8-week) & Monthly (6-month) Progress + 30-Day Consistency:** Computes active days, current & longest streaks, and a transparent Consistency Score (`70% × active_30d/30 + 30% × min(1, active_7d/5)`).
   - **Spaced Repetition Engine:** SM-2-inspired interval ladder (`1d → 3d → 7d → 14d → 30d → 60d`) adjusted by 1–5 self-assessed recall confidence and difficulty (Hard scaled by `0.8×`). Logging a review updates `dsa_problems` and appends an `Activity` entry (`dsa-revision-completed`).
   - **Personalized Recommendations:** Prioritizes unfinished `Attempted` problems, `Overdue`/`Due today` revisions, and classic interview problems targeting weak or uncovered topics (excluding already tracked titles) with 1-click tracking into PostgreSQL.
3. **Frontend Analytics Page & Charts**
   - Added `WeeklyProgressChart`, `MonthlyDifficultyChart`, and `TopicMasteryChart` to `frontend/src/charts.jsx`.
   - Built `frontend/src/DsaAnalyticsPage.jsx` and `frontend/src/DsaAnalyticsPage.css` with KPI cards, student-defined target progress + customization modal, weekly/monthly Recharts, 30-day consistency grid, difficulty balance, topic mastery chart + table, weak topics & coverage gaps, interactive spaced-repetition review modal (1–5 confidence rating), 1-click recommendation tracker, and transparent metric formulas.
   - Wired `DSA Analytics` into the sidebar (`components.jsx`), `App.jsx`, `DsaPage.jsx` ("View analytics" shortcut), and `DashboardPage.jsx` (`dsa-revision-completed` activity label).

---

### 3. API Endpoints Added (Phase 2)

| Method | Path | Purpose | Status Codes |
| --- | --- | --- | --- |
| `GET` | `/dsa/analytics/overview` | Full deterministic DSA analytics payload + methodology | `200`, `401` |
| `GET` | `/dsa/analytics/targets` | Retrieve (or auto-initialize) student-defined DSA targets | `200`, `401` |
| `PUT` | `/dsa/analytics/targets` | Update targets (validates E+M+H=100%, syncs `daily_dsa_goal`) | `200`, `401`, `422` |
| `POST` | `/dsa/analytics/revisions/{problem_id}` | Log spaced repetition review (confidence 1–5, notes), recalculate next review date | `200`, `401`, `404`, `422` |

---

### 4. Verification Results
- **Backend Automated Tests (`unittest` in WSL `.venv`):** 16/16 passing (`test_coding_profiles.py`, `test_leetcode_service.py`, `test_dsa_analytics.py`) against real PostgreSQL with transactional savepoint rollbacks.
- **Frontend ESLint (all Phase 1 & 2 files):** 0 errors, 0 warnings.
- **Frontend Production Build (`npm run build`):** Passed cleanly in 6.98s.

---

### 5. Interview Concepts Added (Phase 2)
- **Spaced Repetition Scheduling (Leitner / SM-2):** Why exponential review intervals improve long-term algorithmic recall while resetting intervals on low confidence prevents false mastery.
- **Composite Mastery Scoring & Avoiding Small-Sample Bias:** Why multiplying completion ratio with difficulty weighting and a volume damping factor (`min(1, solved/5)`) prevents 1/1 Easy solved from claiming 100% topic mastery.
- **Database-Level Cross-Column Constraints:** Enforcing `target_easy_pct + target_medium_pct + target_hard_pct = 100` in both Pydantic (`model_validator`) and PostgreSQL (`CHECK` constraint).


---

## Session 3 — Phase 2 Chart Polish & Phase 3 (AI Placement Preparation Assistant)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Phase 2 Live Polish
- Updated `TopicMasteryChart` tooltip in `frontend/src/charts.jsx` (`offset={16}`, `pointerEvents: 'none'`, `zIndex: 10`) to prevent hover tooltips from obscuring left Y-axis topic labels.

---

### 2. Features Implemented (Phase 3: AI Placement Preparation Assistant)
1. **Modular AI Provider Architecture (`backend/app/services/ai_provider_service.py`)**
   - Implemented a replaceable Strategy-pattern `AIProvider` interface supporting:
     - **`GeminiProvider`**: Calls Google Gemini REST API (`gemini-2.0-flash` default via `httpx`, free-tier available via Google AI Studio, configured via `GEMINI_API_KEY` & `GEMINI_MODEL`).
     - **`OpenAICompatibleProvider`**: Works with OpenAI, Groq (free tier), OpenRouter, or local Ollama (`OPENAI_API_BASE`, `OPENAI_API_KEY`, `OPENAI_MODEL`).
     - **`DeterministicFallbackProvider`**: Always available with zero API keys; produces structured coaching grounded in the student's real PostgreSQL metrics plus a built-in CS interview concept knowledge base (DP, Graphs, Sliding Window/Two Pointers, Binary Search, DBMS, OS, OOP/SOLID, Networks/REST/JWT, Resume/STAR).
   - Automatic graceful degradation: if an external LLM call fails (timeout, 429, network outage), the assistant automatically serves a deterministic reply with `fallback_used=True` so the student never hits a dead end.
   - Privacy-by-design prompts: external LLM system prompts include ONLY non-PII preparation metrics (never email, password hashes, JWTs, or OAuth data).
2. **Preparation Intelligence Engine (`backend/app/services/ai_assistant_service.py`)**
   - **Mentor Overview:** Synthesizes real DSA analytics (reusing Phase 2 `build_dsa_analytics`), skills, roadmap, interview progress, portfolio/resume status, and applications into a personalized briefing, priority action cards, and dynamic starter prompts.
   - **Intelligent Daily Study Planner:** Generates time-boxed schedules (30–600 min across 5 focus modes) prioritizing due spaced-repetition reviews, weak DSA topics, missing role skills, and interviews, with 1-click persistence into `daily_tasks` (`POST /assistant/daily-plan/apply`).
   - **Skill Gap Analysis:** Compares the student's `skills` table (with alias normalization like `Postgres` → `SQL & PostgreSQL`, `FastAPI` → `REST APIs & Backend`) against general placement role benchmarks across 10 roles, listing official documentation references (MDN, Python, React, PostgreSQL, FastAPI, Docker, OSTEP, etc.), hands-on practice tasks, and 1-click tracking into `skills`.
   - **Dynamic Learning Roadmap & DSA Recommendations:** Generates realistic week-by-week milestones adapted to weak DSA topics & missing skills with duplicate-safe 1-click save to `roadmap_tasks` (`POST /assistant/roadmap/apply`), paired with Phase 2 DSA recommendations that explicitly exclude already-mastered (`Strong`) topics.
3. **Persisted Chat History, Ownership Isolation & Rate Limiting**
   - Added `ai_chat_sessions` and `ai_chat_messages` tables via reviewed Alembic migration (`b7238f3e97c9`) with `ON DELETE CASCADE`, `CHECK` constraints, and indexes on `(user_id, updated_at)` and `(session_id, created_at)`.
   - Implemented thread-safe sliding-window per-user rate limiter (`backend/app/core/rate_limiter.py`) returning HTTP `429` with `Retry-After` headers.
   - Enforced strict `user_id == current_user.id` ownership across every session/message query and mutation.
4. **Frontend AI Assistant Workspace (`frontend/src/AiAssistantPage.jsx` & `AiAssistantPage.css`)**
   - Built a 4-tab workspace (`AI Mentor Chat`, `Daily Study Planner`, `Skill Gap Analysis`, `Dynamic Roadmap & DSA`) with session history sidebar, safe formatted message rendering (no `dangerouslySetInnerHTML`), provider status badge, suggested prompts, loading states, error handling, and full dark-theme responsiveness.
   - Wired `AI Assistant` into the sidebar (`components.jsx`), `App.jsx`, `services/api.js`, and Dashboard recent activity (`ai-plan-applied`).

---

### 3. API Endpoints Added (Phase 3)

| Method | Path | Purpose | Status Codes |
| --- | --- | --- | --- |
| `GET` | `/assistant/overview` | Mentor briefing, provider status, priority actions, suggested prompts | `200`, `401` |
| `POST` | `/assistant/daily-plan` | Generate time-boxed daily study schedule (rate-limited) | `200`, `401`, `422`, `429` |
| `POST` | `/assistant/daily-plan/apply` | Save study blocks into `daily_tasks` for today | `201`, `401`, `422` |
| `GET` | `/assistant/skill-gaps` | Compare student skills against role benchmarks (`?role=...`) | `200`, `401` |
| `POST` | `/assistant/roadmap/generate` | Generate adaptive weekly roadmap (rate-limited) | `200`, `401`, `422`, `429` |
| `POST` | `/assistant/roadmap/apply` | Save milestones to `roadmap_tasks` (skips duplicates) | `201`, `401`, `422` |
| `GET` | `/assistant/dsa-recommendations` | Phase 2-powered recommendations excluding mastered topics | `200`, `401` |
| `GET` | `/assistant/chat/sessions` | List owned chat sessions with message counts | `200`, `401` |
| `GET` | `/assistant/chat/sessions/{id}` | Load owned chat session and chronological messages | `200`, `401`, `404` |
| `POST` | `/assistant/chat` | Send chat message, persist user + assistant reply (rate-limited) | `200`, `401`, `404`, `422`, `429` |
| `DELETE` | `/assistant/chat/sessions/{id}` | Delete owned chat session and messages | `204`, `401`, `404` |

---

### 4. Verification Results
- **Backend Automated Tests (`unittest` in WSL `.venv`):** **20/20 passed** (`3.28s`) covering Phases 1, 2, and 3 against real PostgreSQL with transactional savepoint rollbacks.
- **Frontend ESLint (all Phase 1–3 files):** **0 errors, 0 warnings**.
- **Frontend Production Build (`npm run build`):** Passed cleanly (`vite build`).
- **Live Browser Verification:** Verifying `AI Assistant` chat persistence, daily study planner -> Today's Tasks, skill gap analysis -> Track skill, and dynamic roadmap -> Save to Learning Roadmap on `http://localhost:5173`.

---

### 5. Interview Concepts & Q&A (Phase 3)
- **Strategy Pattern for LLM Providers:** Why abstracting `GeminiProvider`, `OpenAICompatibleProvider`, and `DeterministicFallbackProvider` behind a common `AIProvider` protocol prevents vendor lock-in, enables unit testing without API keys, and ensures zero-downtime fallback.
- **Prompt Data Minimization (Privacy & Security):** Sending only aggregated non-PII metrics (solved counts, weak topics, target role) to external LLM APIs while enforcing user-scoped SQL queries and sliding-window rate limiting on the backend.
- **Preventing LLM Hallucination in Student Analytics:** Computing all numeric metrics (mastery scores, skill coverage %, spaced repetition dates) deterministically in Python/SQL rather than asking an LLM to count or guess student progress.
- **Sliding-Window Rate Limiting:** Using a thread-safe `deque` of monotonic timestamps per `(bucket, user_id)` to accurately bound burst requests and emit standard HTTP `429` + `Retry-After` headers.


---

## Session 4 — Phase 3 Provider Audit & Phase 4 (Smart Resume Analyzer)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. AI Provider Runtime Configuration Audit (Credential-Safe)
- Verified `get_provider_status()` against loaded `backend/.env` without printing any secrets:
  - `active_provider`: `deterministic_fallback`
  - `configured_mode`: `auto`
  - `ai_enabled`: `False` (`Deterministic Coach (No API Key Configured)`)
- **How to enable live LLM responses:** Set `GEMINI_API_KEY` (Google AI Studio free tier) or `OPENAI_API_KEY` in `backend/.env` and restart Uvicorn. Leaving keys unset keeps PlacementPath 100% functional on zero-cost deterministic coaching.

---

### 2. Features Implemented (Phase 4: Smart Resume Analyzer)
1. **PDF Text Extraction & Structural Parsing (`backend/app/services/resume_analyzer_service.py`)**
   - Added pure-Python `pypdf>=5.0,<6.0` (ARM64/WSL2 friendly, zero C build toolchain required) to extract text, page count, word count, and SHA-256 content hash directly from the student's existing uploaded PDF (`UPLOAD_DIR / Path(portfolio.resume_path).name`).
   - Validates encrypted, corrupt, and image-only/scanned PDFs (`< 20` non-whitespace characters) with clear `422` guidance.
   - **Boundary-Safe Technical Skill Extractor:** Canonical taxonomy of 35+ technical skill families using negative lookbehind/lookahead regexes (`(?<![A-Za-z0-9+#.])alias(?![A-Za-z0-9+#])`) so `JavaScript` never false-matches `Java` and `Google` never false-matches `Go`.
   - **Section & Impact Extraction:** Detects Education, Experience/Internships, Projects, Certifications, Technical Skills section, GitHub/LinkedIn/Email links, quantified engineering metrics (`%`, `ms`, `x`, user/test/endpoint counts), and strong action verbs.
2. **Explainable Compatibility Score & JD Comparison**
   - Compares resume against pasted Job Description skills & domain keywords (or target role benchmarks when no JD is pasted).
   - **Transparent Formula (0–100):** `45% Skill Match + 20% Keyword Alignment + 20% Structure & Completeness + 15% Impact & Readability`.
   - Every response returns `score_breakdown` (component weight, score, contribution, explanation) and an explicit disclaimer stating it is a deterministic heuristic estimate and does not guarantee ATS passage or hiring outcomes.
   - Optionally appends 1–2 ethical wording tips if an external LLM provider is configured, falling back seamlessly to deterministic suggestions without inventing experience.
3. **Version History, Comparison & Workspace Integrations**
   - Added `resume_analyses` PostgreSQL table via reviewed Alembic migration (`1da484fd4ea4`) using `JSONB` snapshots, 8 `CHECK` constraints, per-user `version_number`, and `ON DELETE CASCADE`.
   - Built `GET /resume-analyzer/compare?base_id=&target_id=` computing exact score deltas, `resume_file_changed` via SHA-256 diff, `newly_added_skills`, `resolved_missing_skills`, and `newly_detected_sections`.
   - Integrated missing-skill recommendations directly with Skills Tracker (`POST /resume-analyzer/apply-skill`) and Learning Roadmap (`POST /resume-analyzer/apply-roadmap-task`) with idempotent duplicate protection.
4. **Frontend Smart Resume Analyzer (`ResumeAnalyzerPage.jsx`, `ResumeAnalyzerPage.css`, `charts.jsx`)**
   - Reuses existing `uploadResume` (`/portfolio/resume`) so students can upload/replace PDFs right on the Analyzer page or from `Resume & Portfolio`.
   - Includes `ResumeScoreBreakdownChart` and `ResumeVersionTrendChart` (Recharts), matched/missing skill & keyword pills, detected section cards, actionable suggestions, 1-click Skills/Roadmap buttons, clickable version history, and side-by-side version comparison.

---

### 3. API Endpoints Added (Phase 4)

| Method | Path | Purpose | Status Codes |
| --- | --- | --- | --- |
| `GET` | `/resume-analyzer/status` | Uploaded PDF status, latest analysis, and version history | `200`, `401` |
| `POST` | `/resume-analyzer/analyze` | Extract PDF text, compare against JD/role, persist new version (rate-limited) | `201`, `401`, `422`, `429` |
| `GET` | `/resume-analyzer/compare` | Side-by-side score & skill delta comparison between two owned versions | `200`, `401`, `404`, `422` |
| `GET` | `/resume-analyzer/history` | List saved resume analyses for current user | `200`, `401` |
| `GET` | `/resume-analyzer/{id}` | Retrieve full detail of an owned analysis | `200`, `401`, `404` |
| `DELETE` | `/resume-analyzer/{id}` | Delete an owned saved analysis | `204`, `401`, `404` |
| `POST` | `/resume-analyzer/apply-skill` | Idempotently add a missing skill to `skills` | `201`, `401`, `422` |
| `POST` | `/resume-analyzer/apply-roadmap-task` | Idempotently add a missing-skill learning task to `roadmap_tasks` | `201`, `401`, `422` |

---

### 4. Verification Results & Limitations
- **Backend Automated Tests (`unittest` in WSL `.venv`):** **25/25 passed** (`4.65s`) across Phases 1–4 against real PostgreSQL with transactional savepoints.
- **Frontend ESLint & Production Build:** **0 errors, 0 warnings** across all Phase 1–4 files; `vite build` succeeded in `6.95s`.
- **Known Limitations:**
  - Scanned image-only PDFs (without embedded OCR text) cannot be parsed without an OCR engine; the analyzer detects this and returns an explicit `422` message.
  - Multi-column heavily stylized PDF layouts can occasionally interleave extracted lines; section detection uses both heading matching and fallback heuristics to stay resilient.
  - Keyword/skill scoring is heuristic and cannot replicate proprietary corporate ATS algorithms.

---

### 5. Technical Interview Questions (Phase 4)
- **Q: How did you prevent false positives like matching `Java` inside `JavaScript` or `Go` inside `Google`?**  
  *A:* Every skill alias is compiled with custom boundary assertions `(?<![A-Za-z0-9+#.])alias(?![A-Za-z0-9+#])` instead of naive substring checks or `\b` (which breaks on symbols like `C++` or `.js`).
- **Q: Why store SHA-256 hashes of uploaded resume PDFs alongside `version_number`?**  
  *A:* A student may re-analyze the *same* PDF against two different job descriptions, or upload a revised PDF against the *same* job description. Comparing `resume_sha256` lets the comparison engine accurately report whether the underlying PDF file actually changed without storing duplicate binary blobs.
- **Q: How do you protect uploaded resumes from unauthorized access or path traversal?**  
  *A:* Resumes are stored outside the repo in `~/.placementpath/resumes` with `0700`/`0600` permissions using UUID filenames (`{user_id}_{uuid}.pdf`), lookups always resolve `UPLOAD_DIR / Path(portfolio.resume_path).name`, and every analysis/compare/delete endpoint filters strictly on `ResumeAnalysis.user_id == current_user.id`.


---

## Session 5 — Phase 5 (AI Interview Preparation)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Features Implemented (Phase 5: AI Interview Preparation)
1. **Database Models & Reviewed Migration (`49863249564f`)**
   - Added `mock_interview_sessions` and `mock_interview_answers` tables (`backend/app/models/mock_interview.py`) with `JSONB` arrays (`expected_concepts`, `matched_concepts`, `missed_concepts`, `improvement_tips`, `strengths`, `improvement_areas`), 9 PostgreSQL `CHECK` constraints, `ON DELETE CASCADE`, and indexes on `user_id`, `session_id`, and `started_at`.
   - Kept existing `interview_questions` and `interview_progress` tables and `/interviews/progress` endpoints 100% intact.
2. **Curated Role-Based Interview Bank & Deterministic Evaluation Engine (`backend/app/services/interview_prep_service.py`)**
   - Built a 25-question curated bank spanning all 7 placement interview pillars: **Java**, **DSA**, **DBMS**, **OS**, **Computer Networks**, **OOP**, and **Behavioral & HR**, each tagged with difficulty (`Beginner` / `Intermediate` / `Advanced`), target role relevance, alias-backed `expected_concepts`, and a concise model `reference_answer`.
   - **Smart Question Selection:** Prioritizes unseen questions and role-relevant topics, and uses round-robin domain selection for `Mixed` full-loop interviews.
   - **Explainable 3-Part Rubric Evaluation (0–100):**
     - `55%` Key Concept Coverage (alias-matched concepts -> explicit `matched_concepts` & `missed_concepts`)
     - `25%` Clarity & Structure (concise 40–260 word range + multi-sentence structure; detects non-answers like `"idk"`)
     - `20%` Technical Depth & Examples (Big-O complexity, metrics, trade-offs, concrete examples / STAR markers)
   - Runs in zero-cost deterministic fallback mode when no external AI key is configured, and optionally appends 1 LLM coaching tip without altering deterministic numeric scores if an external AI provider is configured later.
3. **API Endpoints (`backend/app/routers/mock_interview.py`)**
   - All JWT-authenticated, ownership-scoped (`user_id == current_user.id`), and rate-limited (`15` sessions / `40` answer evaluations per 10 min):
     - `GET /interviews/ai/analytics` — Domain breakdown, score trend, weakest category, recent sessions
     - `GET /interviews/ai/catalog` — Filterable technical & HR catalog
     - `POST /interviews/ai/sessions` — Create a new role/category/difficulty mock session
     - `GET /interviews/ai/sessions` & `GET /interviews/ai/sessions/{id}` — List & inspect owned sessions (hiding model reference answers until answered or session completed)
     - `POST /interviews/ai/sessions/{id}/answers/{answer_id}` — Evaluate answer, auto-complete session when all questions are answered, log `Activity`
     - `POST /interviews/ai/sessions/{id}/complete` — Finish early and compute final summary
     - `DELETE /interviews/ai/sessions/{id}` — Delete owned session
4. **Upgraded Frontend (`InterviewsPage.jsx`, `InterviewsPage.css`, `charts.jsx`)**
   - 3-tab SaaS experience inside **Mock Interviews**:
     - **AI Mock Interview:** Configure Role/Round/Difficulty/Count → Interactive Q&A runner with stepper pills, live word counter, instant rubric breakdown, covered/missed concept chips, improvement tips, revealable model answer, and final session summary card.
     - **History & Progress:** 4 KPI cards, Recharts `InterviewScoreTrendChart` & `InterviewCategoryChart`, and clickable session history.
     - **Study Question Bank:** Preserves the original PostgreSQL checklist UI seamlessly.

---

### 2. Verification Results
- **Backend Automated Tests (`test_mock_interview.py` + Phases 1–4):** **29/29 passed** against real PostgreSQL with transactional savepoints.
- **Frontend ESLint & Production Build:** **0 errors, 0 warnings** across all Phase 1–5 files; `vite build` passed in `7.04s`.
- **Live Browser Verification:** Verified full mock interview start → answer evaluation → session completion → History & Progress charts → Study Question Bank preservation on `http://localhost:5173`.

---

### 3. Technical Interview Questions (Phase 5)
- **Q: Why hide `reference_answer` in the API response until the question is answered or the session completes?**  
  *A:* Enforcing reveal rules server-side (`ans.reference_answer if (ans.answered_at is not None or session.status == "completed") else None`) prevents students or network-tab inspection from accidentally seeing model answers mid-mock before attempting recall.
- **Q: How did you design fair deterministic evaluation before connecting a paid LLM?**  
  *A:* Each question defines canonical `ConceptSpec` items with multi-phrase aliases (e.g., `"o(log n)"`, `"red-black"`, `"treeify"`). Combining alias-based concept coverage (55%), structural clarity & non-answer detection (25%), and complexity/example depth signals (20%) produces reproducible, explainable feedback with zero API cost.
- **Q: Why use `selectinload(MockInterviewSession.answers)` when fetching a mock session?**  
  *A:* Eager-loading answers in one batched `IN` query avoids N+1 SQL queries and ensures `answers` are loaded before the session is serialized or mutated.


---

## Session 6 — Phase 6 (Job and Internship Discovery) & Phase 1–6 Git Checkpoint
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Features Implemented (Phase 6: Job and Internship Discovery)
1. **Database Models & Reviewed Migration (`365bdd53e69b`)**
   - Added `job_opportunities` and `saved_opportunities` tables (`backend/app/models/job_opportunity.py`) with 5 PostgreSQL `CHECK` constraints (`opportunity_type`, `experience_level`, `work_mode`, non-blank title/company), `JSONB` `required_skills`, SHA-256 `dedup_hash`, nullable `owner_user_id` (`NULL` = shared public feed listing, non-null = user-owned manual import with `ON DELETE CASCADE`), `UniqueConstraint('user_id', 'opportunity_id')`, and `linked_application_id` FK (`ON DELETE SET NULL`) to `applications.id`.
2. **Modular Permitted Job Provider Architecture (`backend/app/services/job_provider_service.py`)**
   - `RemotivePublicProvider`: Permitted public remote-tech JSON API (no credentials required).
   - `ArbeitnowPublicProvider`: Permitted public jobs JSON API (no credentials required).
   - `AdzunaIndiaProvider`: Official India jobs API adapter that activates automatically only when `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` are configured in `backend/.env` (documented in `backend/.env.example`, zero hardcoded keys).
   - Strictly avoids scraping restricted websites or generating fake job listings; every listing displays explicit source attribution and `last_synced_at`.
3. **Explainable Matching, Dedup & Discovery Engine (`backend/app/services/job_discovery_service.py`)**
   - Combines canonical skills from the student's **Skills Tracker** and latest **Resume Analysis** (`extracted_skills`) with `target_role`.
   - Deterministic compatibility formula: `60% Skill Overlap + 25% Role Alignment + 15% Fresher/India Eligibility Fit`.
   - Supports SHA-256 deduplication (`owner_user_id | company | title | apply_url`), expired-deadline detection (`application_deadline < today`, hidden by default with `include_expired` toggle), and multi-criteria filtering (`q`, `role`, `location`, `experience_level`, `work_mode`, `opportunity_type`, `skill`, `has_compensation`, `saved_only`, `include_expired`).
4. **API Endpoints (`backend/app/routers/job_opportunity.py`)**
   - All JWT-authenticated with ownership/visibility enforcement:
     - `GET /jobs/discover` — Filtered, scored discovery list with provider attribution and hidden-expired counts
     - `POST /jobs/sync` — Rate-limited (`5` requests / 5 min) sync across enabled permitted public feeds
     - `POST /jobs/import` — User-scoped manual official listing import with `409 Conflict` duplicate detection and `Activity` logging
     - `DELETE /jobs/{id}` — Deletes only the current user's own manual imports (`403` for shared public listings, `404` for other users' private imports)
     - `POST /jobs/{id}/save` & `DELETE /jobs/{id}/save` — Idempotent bookmarking
     - `POST /jobs/{id}/track-application` — Idempotent 1-click creation/linking inside `applications` (Job Application Tracker) + `Activity` logging
     - `POST /jobs/apply-skill` & `POST /jobs/apply-roadmap-task` — 1-click integration of missing skills into Skills Tracker and Learning Roadmap
5. **Frontend UI (`JobsPage.jsx`, `JobsPage.css`, `components.jsx`, `App.jsx`, `DashboardPage.jsx`, `api.js`)**
   - Added **Job Discovery** to the sidebar right above **Applications**.
   - Built KPI strip, transparent scoring & provider attribution panel, multi-filter toolbar, opportunity cards with match score breakdown, matched/missing skill pills (`+ Skill` & `+ Roadmap`), deadline/expired badges, Save toggle, `Track in Applications`, direct `Apply officially` link, and **Import Official Opportunity** modal.

---

### 2. Verification Results
- **Backend Automated Tests (`test_job_discovery.py` + Phases 1–5):** **35/35 passed** (`6.65s`) against real PostgreSQL 16 with transactional savepoints.
- **Frontend ESLint & Production Build:** **0 errors, 0 warnings** across all Phase 1–6 files; `vite build` passed.
- **Live Browser Verification (Phase 6 on `http://localhost:5173`):**
  - `Sync public feeds` succeeded (`2/2` feeds: Remotive + Arbeitnow, `0` errors).
  - Manual import of active India internship (`Razorpay Campus Drive`) scored `81%` using Skills Tracker + Resume Analysis (`12` skills); clicking `+ Skill` on missing `Kubernetes` live-recalculated the score to `91%` (`13` skills).
  - Expired listing (`ArchiveTech India`, `2026-12-01`) hidden by default (`1 expired hidden`) and revealed cleanly with `Include expired`.
  - `Track in Applications` persisted directly into the **Applications** page with deadline, URL, and notes intact.
  - Caught and fixed a minor CSS issue where `.jobs-import-modal` lacked an opaque white/dark background fill.
  - **0 console errors and 0 HTTP 4xx/5xx errors** across 50 requests.
- **AI Runtime Configuration Confirmed:** Currently running in **deterministic fallback mode** (`AI_PROVIDER=auto`, no external LLM keys configured).

---

### 3. Technical Interview Questions (Phase 6)
- **Q: How do you store both shared public-feed listings and private student-imported listings in one `job_opportunities` table without data leaks?**  
  *A:* Using a nullable `owner_user_id` column (`NULL` for shared public-feed records, `user.id` for private manual imports). Every read query filters on `owner_user_id IS NULL OR owner_user_id == current_user.id`, and `DELETE` strictly enforces `owner_user_id == current_user.id` (returning `403` for shared rows and `404` for another user's private ID so private IDs are never enumerated).
- **Q: How did you prevent duplicate listings across repeated feed syncs and manual imports?**  
  *A:* Each opportunity computes a deterministic SHA-256 `dedup_hash` over `owner_user_id | normalized_company | normalized_title | normalized_apply_url`. Feed sync skips hashes already present in `owner_user_id IS NULL`, and manual imports return HTTP `409 Conflict` on collision.
- **Q: How did you avoid creating duplicate Job Application Tracker entries when a student clicks "Track in Applications" twice?**  
  *A:* `POST /jobs/{id}/track-application` checks both `SavedOpportunity.linked_application_id` and existing `Application` rows matching `(user_id, job_link)` or case-insensitive `(company_name, job_role)` before inserting, returning `already_tracked: true` with the existing `application_id` when found.


---

## Session 7 — Phase 7 (Placement Readiness Dashboard)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Features Implemented
- **Database Model & Reviewed Migration (`c48c7f0759fc`):** Added `readiness_snapshots` (`backend/app/models/readiness_snapshot.py`) with `UniqueConstraint('user_id', 'snapshot_date')`, `CHECK (overall_score BETWEEN 0 AND 100)`, and `JSONB pillar_scores`.
- **Explainable 7-Pillar Engine (`backend/app/services/readiness_service.py`):** Synthesizes real student records across **DSA Preparation (25%)**, **Technical Skills (15%)**, **Coding Consistency (15%)**, **Interview Preparation (15%)**, **Resume Readiness (15%)**, **Project Portfolio (10%)**, and **Application Activity (5%)** into an auditable 0–100 score, band label, transparent per-pillar formulas, explicit non-predictive disclaimer, daily snapshot history, and prioritized next-best-step recommendations.
- **API & Frontend (`backend/app/routers/readiness.py`, `frontend/src/ReadinessPage.jsx`, `ReadinessPage.css`, `charts.jsx`):** Added `GET /readiness/overview` (with optional `?role=` preview) and `POST /readiness/snapshot`, SVG radial score gauge, Recharts `ReadinessPillarChart` & `ReadinessTrendChart`, 7 transparent pillar cards with 1-click module jumps, and sidebar entry right below **Dashboard**.

### 2. Verification Results
- **Backend Automated Tests (`test_readiness.py` + Phases 1–6):** **39/39 passed** (`6.92s`).
- **Live Browser Verification (`http://localhost:5173`):** Overall score `30/100` (`Getting Started`) computed live from real verification data (`Resume Readiness: 87/100`, `Interview Preparation: 32/100`, `DSA: 29/100`, `Applications: 17/100`, `Skills: 15/100`, `Consistency: 12/100`, `Portfolio: 0/100`); switching target-role preview to `Data Analyst` recalculated live to `29/100`; `Save snapshot` persisted cleanly; 0 console errors and 0 HTTP 4xx/5xx errors.

---

## Session 8 — Phase 8 (College-Level Placement Management Platform)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Features Implemented
- **RBAC & Multi-Tenant Schema (`backend/app/models/college.py`, `user.py`, `dependencies.py`, reviewed migration `0f78513ddeff`):**
  - Added `role` (`student` / `faculty` / `admin` CHECK constraint), `college_id`, and `is_active` to `users` (public registration and OAuth hardcode `role="student"`).
  - Created 9 normalized college tables (`colleges`, `departments`, `academic_batches`, `sections`, `student_enrollments`, `faculty_assignments`, `faculty_assigned_tasks`, `student_task_completions`, `audit_logs`) with strict FKs, `UNIQUE`/`CHECK` constraints, and indexes.
  - Added safe operator CLI `backend/scripts/promote_admin.py` (no public admin signup, no hardcoded credentials).
- **Privacy-First Analytics, Assigned Tasks & CSV Exports (`backend/app/services/college_service.py`, `backend/app/routers/college.py`):**
  - Enforces role guard + college tenant isolation + explicit `(batch_id, section_id)` faculty authorization + student `share_progress_with_faculty` privacy consent.
  - Excludes uploaded resume PDFs, AI Mentor chats, mock transcripts, and student emails from faculty analytics and CSV exports; neutralizes CSV formula injection (`_csv_safe`).
  - Records immutable `audit_logs` on all privileged actions (structure changes, role updates, enrollments, faculty permission grants/revocations, task assignments, CSV exports, and privacy updates).
- **Role-Aware Frontend (`CollegeTasksPage.jsx`, `FacultyDashboardPage.jsx`, `AdminConsolePage.jsx`, `CollegePlatform.css`):**
  - Dynamic sidebar showing `College Tasks` for students, `Faculty Dashboard` for `faculty`/`admin`, and `Admin Console` strictly for `admin`.
  - Built charts (`ReadinessDistributionChart`, `TopicGapBarChart`), batch summaries, support-needed alerts, task assignment & completion monitor, and CSV report export buttons.

### 2. Verification Results & Bugs Fixed During Live QA
- **Backend Automated RBAC/Privacy Tests (`test_college_platform.py` + Phases 1–7):** **41/41 passed** (`9.03s`).
- **Live 3-Role Browser Verification (`Admin` → `Faculty` → `Student`):**
  - Live QA caught a real section-scoped task assignment bug (frontend dropdown dropped `section_id`, triggering our backend's `403` guard) and a sidebar clipping issue with 15 nav items.
  - Fixed composite `{batch_id}:{section_id}` scope selection in `FacultyDashboardPage.jsx` and added flex scrolling to `.sidebar`/`.side-nav` in `App.css`.
  - Re-verified end-to-end across all 3 roles: Admin created `CSE` → `B.Tech CSE 2027` → `Section A`, enrolled student `23CS101`, promoted faculty & granted `Section A only` scope, verified 7+ audit logs; Faculty viewed scoped analytics, exported both Student & Batch CSVs (`HTTP 200`), and assigned `"Solve 3 Graph BFS/DFS Problems"` (`HTTP 201`); Student saw enrollment/privacy banner and marked the task `Completed` with **0 console errors and 0 HTTP 4xx/5xx errors**.

---

## Session 9 — Phase 9 (Production Readiness & Final Quality Assurance)
**Date:** December 26, 2026  
**Branch:** `development/v1.1`

### 1. Hardening, Performance & DevOps Implemented
- **Security & Observability (`backend/app/main.py`, `auth.py`, `oauth.py`, `rate_limiter.py`):**
  - Added HTTP security headers middleware (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, and production `Strict-Transport-Security`), production `https_only` OAuth session cookies, safe global 500 JSON handler, and structured request latency logging (never logging secrets/headers).
  - Added brute-force rate limiting on `POST /auth/login` (20 req/5m) and `POST /auth/register` (10 req/10m) and `user.is_active` checks across login, JWT dependency, and OAuth.
  - Added `/health` (with `ai_provider_mode`) and `/health/ready` (`SELECT 1` DB readiness probe) plus backwards-compatible `limit`/`offset` pagination on `/dsa`, `/applications`, and `/college/admin/audit-logs`.
- **Frontend Optimization & 0-Error Lint (`frontend/`):**
  - Consolidated `lucide-react` and `recharts` directly into `frontend/package.json`.
  - Implemented `React.lazy` + `Suspense` route splitting in `App.jsx` and Rollup `manualChunks` (`vendor-react`, `vendor-icons`, `vendor-charts`) in `vite.config.js` — shrinking the main app bundle by **87%** (`520.80 kB` → **`66.86 kB`**, `18.56 kB` gzip, `0` chunk warnings).
  - Resolved all 5 legacy V1.0 `react-hooks/set-state-in-effect` ESLint errors so `npm run lint` passes with **0 errors, 0 warnings** across the entire repository.
- **Containers, CI & Documentation:**
  - Created ARM64/AMD64-compatible `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, and `.github/workflows/ci.yml`.
  - Authored `ARCHITECTURE.md`, `DEPLOYMENT.md`, `SECURITY.md`, and `INTERVIEW_GUIDE.md`, and finalized `README.md`, `ROADMAP.md`, and `DEVELOPMENT_LOG.md`.

### 2. Final Verification Results
- **Backend Automated Suite (`unittest` + PostgreSQL 16):** **46 / 46 tests passing** (`12.49s`), including `test_security_and_production.py` (security headers, `/health/ready`, JWT expiry/tampering, deactivated users, login rate limiting `429`, spoofed PDF rejection, pagination, and realistic 50-problem volume latency of `36.4 ms`).
- **Frontend ESLint & Production Build:** **0 errors, 0 warnings** repo-wide; `vite build` passed in `7.32s`.
- **Live End-to-End Browser QA:** Verified all 7 lazy-loaded student modules + desktop (`1440×900`) & mobile (`390×844`) responsive drawer/stacking with **0 console errors and 0 HTTP 4xx/5xx errors**.


---

## PlacementPath 2.0 — Phase 3: Personalised Student Onboarding & Action-Oriented Dashboard

### What Was Implemented
1. **Student Onboarding Profile & Actionable Daily Tasks Schema (`2685ae4f59b6`)**:
   - Added strictly additive PostgreSQL migration `backend/alembic/versions/2685ae4f59b6_add_student_profiles_and_actionable_.py` creating `student_profiles` (1:1 with `users`) and extending `daily_tasks` with `category`, `track_slug`, `topic`, `difficulty`, `estimated_minutes`, `platform`, `resource_url`, `status`, `source_problem_id`, `source_catalog_key`, and `ai_generated` (preserving all existing student records and dormant tables).
2. **Curated External Resource Catalogue (`backend/app/data/resource_catalog.py`)**:
   - Verified external problem and learning URLs across all 6 tracks (`dsa`, `aptitude`, `development`, `ai_tech`, `core_cs`, `communication`) covering LeetCode, HackerRank, IndiaBix, Microsoft Learn, and official technical docs — eliminating fabricated URLs or placeholder links.
3. **Onboarding & Daily Command Centre API (`backend/app/routers/onboarding.py`, `backend/app/services/onboarding_dashboard_service.py`)**:
   - `GET/PUT /onboarding/profile`, `POST /onboarding/complete` (non-destructive seeding of skills and roadmap milestones + initial daily plan generation).
   - `GET /dashboard/today`, `POST /dashboard/today/generate`, `PUT /dashboard/today/customize`, `POST /dashboard/tasks`, and `PATCH /dashboard/tasks/{task_id}/action` (`complete`, `undo`, `skip`, `reschedule`).
   - Completing a task logs `Activity` and synchronizes spaced-repetition revision timestamps when linked to a tracked `DSAProblem`.
   - Explicitly separates `manually_logged_dsa_solved` from `external_synced_dsa_solved` and labels AI Mentor recommendations honestly (`Deterministic Mentor — Fallback Mode` when no LLM key is configured).
4. **Frontend Redesign & Module Realignment**:
   - Created 5-step `OnboardingWizard.jsx` + `OnboardingWizard.css` (auto-opens for brand-new accounts; non-blocking setup prompt for existing students so zero data is lost).
   - Rebuilt `DashboardPage.jsx` + `DashboardPage.css` with a compact greeting/goal header strip and **Today's Preparation Plan** immediately visible above the fold (`Start ↗`, `Done`/`Undo`, `Tomorrow`, `Skip`, inline `Customize Plan`, `Add Task`).
   - Moved weekly `DsaChart` and `StudyChart` into **My Progress → Weekly Activity Charts** (`ProgressHubPage.jsx`).
   - Moved **System Diagnostics & Backend Health** (`/health` + `/health/ready`) into **Settings** (`SettingsPage.jsx`).

### Verification Results
- **Database Migration:** `alembic upgrade head` -> `2685ae4f59b6 (head)` applied cleanly.
- **Automated Backend Tests:** **54/54 passing** (`14.50s`), including 9 transactional PostgreSQL integration tests in `backend/tests/test_onboarding_dashboard.py` covering strict daily study-time budget caps, distinct career-goal/skill/availability plans, completed-task non-repetition on refresh, and deep-URL verification across the entire resource catalogue.
- **Frontend Quality Gates:** ESLint **0 errors, 0 warnings**; `vite build` clean.
- **Live Browser Verification (`1440×900`):** Verified existing-user 5-step onboarding (skipping Step 4), above-the-fold Today's Preparation Plan with real LeetCode/IndiaBix/GitHub URLs, `Done`/`Reschedule`/`Skip`/`Customize Plan` actions, existing DSA/skills preservation, `My Progress → Weekly Activity Charts`, `Settings → System Diagnostics`, and 6+2 student-only sidebar with **0 console errors and 0 HTTP 4xx/5xx errors**.


---

## PlacementPath 2.0 — Phase 4: Unified Preparation & Intelligent Progress Tracking

### What Was Implemented
1. **Curated 6-Track Curriculum & Problem Catalogue (`backend/app/data/preparation_curriculum.py`)**:
   - **DSA (17 structured topics):** Programming Fundamentals → Arrays → Strings → Hashing → Sorting → Binary Search → Two Pointers → Sliding Window → Linked Lists → Stacks & Queues → Recursion → Backtracking → Trees & BST → Heaps & Priority Queues → Graphs → Greedy Algorithms → Dynamic Programming, with **55 curated problems** across LeetCode (49), HackerRank (3), and GeeksforGeeks (3), each with direct verified HTTPS problem URLs, platform problem ID, subtopic, difficulty, estimated solving time, prerequisites, and explicit `is_premium` flags.
   - **Aptitude & Logical Reasoning (14 topics):** Number System, Simplification, Percentages, Ratio & Proportion, Averages, Profit & Loss, Simple & Compound Interest, Time & Work, Time/Speed/Distance, Probability, Permutations & Combinations, Data Interpretation, Logical Reasoning, Verbal Ability (topic-specific IndiaBix resources).
   - **Development & Projects (8 paths):** Frontend, Backend, Full-Stack, Git & GitHub, Databases, REST APIs, Software Testing, Deployment + custom project milestones with optional repository URLs.
   - **AI & Technical Skills (10 prerequisite-ordered paths):** AI Fundamentals → ML Fundamentals → Python for AI → Generative AI → LLMs → Prompt Engineering → AI APIs → Embeddings & Vector DBs → RAG → Applied AI Projects (Microsoft Learn, Google AI Docs, Pandas/NumPy/PostgreSQL Docs).
   - **Core Computer Science (4 subjects):** OOP, DBMS, Operating Systems, Computer Networks.
   - **Communication Skills (6 topics):** JAM Practice, Group Discussions, Self-Introduction, English Communication, Behavioural Questions (STAR), HR Interview Preparation + manual self-reflection session log (with explicit disclaimer that no automated speech evaluation is claimed).
2. **Additive PostgreSQL Schema (`7b42c9e1a308`)**:
   - Added `student_profiles.track_focus_topics` JSONB column (lets experienced students choose their starting level & topic without starting from zero).
   - Created `coding_problem_attempts`, `topic_resource_progress`, `development_milestones`, and `communication_sessions` with strict `CHECK`/`UNIQUE` constraints and zero destructive changes.
3. **Granular Coding Attempt, Spaced Repetition & Mastery Engine (`backend/app/services/preparation_service.py`, `backend/app/routers/preparation.py`)**:
   - Preserves complete multi-attempt history per problem without ever double-counting unique solved problems (`unique_solved_incremented` strictly enforced).
   - Spaced repetition rules: `solved_independently` (+7d → 14d → 30d → 60d), `solved_with_hints` (+3d), `solved_after_solution` (+1d), `needs_revision` (+2d), `attempted_unable` (+1d + prerequisite & easier related problem recommendation).
   - Transparent multi-factor topic mastery classification (`Not started`, `Learning`, `Practising`, `Needs revision`, `Demonstrated proficiency`) combining concept completion (25%), independent solving (40%), difficulty coverage (20%), and revision health (15%).
   - Bi-directional Dashboard ↔ My Preparation ↔ My Progress synchronization while preserving the strict daily time-budget cap.
   - Structured Phase 5 AI Mentor context endpoint (`GET /preparation/mentor-context`), deterministic-ready with zero LLM dependency.
4. **Unified Frontend (`PreparationHubPage.jsx`, `ProgressHubPage.jsx`)**:
   - Clean 6-track learning studio (`Select Track → Select Topic → Learn Concept → Practise Problems → Record Attempt → Review Progress → Continue or Revise`) + redesigned `My Progress` (`Preparation Progress` default view separating manually logged vs. externally synchronised coding profiles).

### Verification Results
- **Database Migration:** `alembic upgrade head` → `7b42c9e1a308 (head)`.
- **Automated Backend Tests:** **60/60 passing** (`18.24s`), including 6 new comprehensive Phase 4 integration test methods in `backend/tests/test_preparation_and_progress.py`.
- **Frontend Quality Gates:** ESLint **0 errors, 0 warnings**; Vite production build clean.
- **Live Browser Verification (`1440×900` + `390×844` mobile):** Verified all 6 tracks, DSA `Hashing` resource completion, external `LeetCode` launch without auto-solving, assisted attempt (`3d` revision) → independent reattempt (`7d` revision, zero double counting), Dashboard & My Progress sync, Development milestone, Communication practice session + disclaimer, logout/re-login persistence, and mobile responsiveness with **0 console errors and 0 HTTP 4xx/5xx errors**.


---

## PlacementPath 2.0 — Phase 5: AI Mentor & Central Intelligence

### What Was Implemented
1. **Additive PostgreSQL Migration (`9e31f4a2b710_add_phase5_mentor_intelligence_tables.py`, revises `7b42c9e1a308`)**:
   - Added `student_profiles.study_mode` (`standard | light | exam_period`, default `standard`, PostgreSQL `CHECK` constraint) and `student_profiles.mentor_preferences` (`JSONB`).
   - Added `ai_chat_messages.metadata_json` (`JSONB`) to persist structured `recorded_facts`, `recommendations`, `action_links`, and `engine_source` per assistant turn without changing legacy `/assistant/*` tables.
   - Created `dsa_guidance_logs` (`stage_requested BETWEEN 1 AND 6`, `explicit_solution_confirmed`, `engine_source`) strictly isolated from `coding_problem_attempts` and `dsa_problems` so requesting hints or explanations never marks a problem solved.
2. **Unified Student Intelligence & Adaptive Planning Engine (`backend/app/services/mentor_intelligence_service.py`, `backend/app/schemas/mentor.py`, `backend/app/routers/mentor.py`)**:
   - **`GET /mentor/intelligence` & `PUT /mentor/preferences`:** Aggregates real stored student state across profile, unified 6-track progress, coding attempts, independent vs. assisted breakdown, overdue/upcoming revisions, milestones, communication logs, today's tasks, and explainable `compute_placement_readiness`. Computes transparent adaptive rules (`STUDY_MODE_ADAPTATION`, `OVERDUE_REVISIONS`, `REPEATED_FAILURES`, `ASSISTED_REATTEMPT`, `DIFFICULTY_PROGRESSION`, `INACTIVE_TRACK`, `NEW_STUDENT_START`, `COMPLETE_TODAY_PLAN`).
   - **`POST /mentor/daily-plan`:** Intelligent Daily Planner honoring `available_minutes`, `study_mode` caps (`light <= 45 min`, `exam_period <= 30 min`), and disabled tracks; attaches an explicit `reason` per task; preserves all completed tasks on Dashboard regeneration (`apply_to_dashboard=True`).
   - **`GET/POST/DELETE /mentor/chat/*`:** Context-aware AI Mentor Chat with live PostgreSQL context on every turn (not stale chat history), sliding 8-message memory window, student isolation (`404` on cross-student session IDs), prompt-injection resistance (`_detect_prompt_injection`), PII stripping before optional external LLM calls, strict output validation (`_validate_external_ai_reply`), and automatic deterministic fallback.
   - **`GET /mentor/dsa-problems` & `POST /mentor/dsa-guidance`:** 6-Stage Progressive Guided DSA Coach (`1. Understand → 2. Concept → 3. Small Hint → 4. Approach → 5. Pseudocode → 6. Code Explanation & Solution`). Stage 6 returns HTTP `400` unless `explicit_solution_confirmed=True` and logs exclusively to `dsa_guidance_logs`.
   - **`GET /mentor/weekly-review`:** Honest 7-day vs. prior-7-day performance review; omits week-over-week % changes when `has_previous_week_data=False` and returns `null` independent/assisted percentages when zero problems are solved.
   - **Rate Limiting:** Applied server-side via `app.core.rate_limiter` (`30/10m` chat, `25/10m` daily plan, `40/10m` DSA guidance).
3. **Dashboard Intelligence Integration (`backend/app/services/onboarding_dashboard_service.py`, `frontend/src/DashboardPage.jsx`)**:
   - Enriched `GET /dashboard/today` mentor recommendation with `reason_for_recommendation`, `weak_topic_alert`, `weekly_insight`, `suggested_next_action`, and direct `target_page` navigation while keeping the compact above-the-fold Dashboard layout intact.
4. **Redesigned AI Mentor Studio (`frontend/src/AiAssistantPage.jsx`, `frontend/src/AiAssistantPage.css`)**:
   - Four integrated tabs (`AI Mentor Chat`, `Smart Planner & Guidance`, `Guided DSA Coach`, `Weekly Review`) sharing a live 5-metric student context bar, transparent `Deterministic Coach (No API Key Configured)` / active AI provider badge, mobile responsive layout, and zero extra sidebar items.

### AI Provider Configuration (Zero Mandatory Paid Dependencies)
- Configured strictly via `backend/.env`: `AI_PROVIDER=auto|gemini|openai_compatible|fallback`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `OPENAI_API_KEY`, `OPENAI_API_BASE`, `OPENAI_MODEL`.
- Currently operates in **zero-cost deterministic intelligence mode** (no API key configured); every UI surface explicitly labels the engine source.

### Verification Results
- **Database Migration:** `alembic upgrade head` → `9e31f4a2b710 (head)`.
- **Automated Backend Tests:** **68/68 passing** (`11.13s`), including 8 new comprehensive Phase 5 test suites in `backend/tests/test_mentor_intelligence.py` verifying all 15 mandatory scenarios (new vs. experienced student, weak hashing, overdue revisions, study time & light/exam caps, disabled tracks, incomplete tasks, unavailable AI provider & invalid HTML AI response fallback, cross-student isolation & prompt injection refusal, completed-task preservation during plan regeneration, dynamic post-progress recommendation updates, conversation persistence, 6-stage Guided DSA isolation & Stage 6 confirmation gate, and all 60 Phase 1–4 tests).
- **Frontend Quality Gates:** ESLint **0 errors, 0 warnings**; Vite production build clean.
- **Live Browser Verification (`1440×900` + `390×844` mobile):** Verified Dashboard Mentor Intelligence card, structured AI Mentor Chat (`Recorded Facts` / `Recommended Next Steps` / `Action Links`), Smart Planner (`Standard` / `Light Day` / `Exam Period` + `Sync to Dashboard` preserving completed tasks), 6-Stage Guided DSA Coach (Stage 6 blocked without confirmation, unlocked with checkbox, zero impact on verified solved counts), Weekly Review, conversation persistence across logout/re-login, mobile layout, and polished styled tab controls — **0 console errors and 0 unexpected HTTP 4xx/5xx errors**.

### Technical Interview Concepts & Questions (Phase 5)
- **Why combine deterministic intelligence with optional LLMs instead of calling an LLM directly?** Deterministic SQL analytics guarantee zero hallucinated statistics, zero cost when unconfigured, sub-100ms latency, and predictable graceful degradation when external APIs fail or return malformed output; the LLM only enhances natural-language explanation on top of verified server-side facts.
- **How do you prevent prompt injection and cross-tenant leakage in an AI Mentor?** Enforce ownership filters (`user_id == current_user.id`) at every DB query before constructing context, strip PII (emails/names) from outbound LLM prompts, run regex/rule screening for system-override attempts, validate outbound LLM replies against length/markup rules, and never allow LLM output to invoke write mutations on student tables directly.


---

## PlacementPath 2.0 — Phase 6: Career Preparation Consolidation

### What Was Implemented
1. **Additive PostgreSQL Migration (`c8a4f2d19b30_add_phase6_career_consolidation.py`, revises `9e31f4a2b710`)**:
   - Upgraded `applications` non-destructively to support all 9 Phase 6 lifecycle statuses (`Saved`, `Applied`, `Assessment scheduled`, `Assessment completed`, `Interview scheduled`, `Interview completed`, `Offer received`, `Rejected`, `Withdrawn`, plus legacy compatibility) and added `job_description`, `resume_version_used`, `interview_date`, `follow_up_date`, and `status_history` (`JSONB`).
   - Upgraded `portfolios` (`portfolio_url`, `phone`, `location`, `headline`, `achievements`, `external_ai_resume_consent`) and `portfolio_projects` (`tech_stack`, `github_url`, `live_url`, `status`, `contributions`, `features`, `challenges`, `architecture_overview`, `verified_metrics`, `included_in_resume`, `source_milestone_id` FK → `development_milestones.id`).
   - Created 3 new student-owned tables: `resume_builder_versions`, `interview_question_attempts`, and `company_prep_plans`.
2. **Unified Career Consolidation Backend (`backend/app/services/career_service.py`, `backend/app/services/resume_pdf_service.py`, `backend/app/routers/career.py`, `backend/app/schemas/career.py`)**:
   - **Personalised Career Overview & Inline Profile (`GET /career/overview`, `PUT /career/profile`):** Aggregates academic profile, target roles, readiness, skills, coding prep, projects/milestones, certifications, achievements, communication sessions, applications, and explicit external-AI resume consent without repeating onboarding.
   - **ATS Resume Builder & Real PDF Export (`/career/resumes/*`):** 3 ATS templates (`classic_ats`, `modern_clean`, `compact_tech`), section reordering, multi-version management, zero-dependency pure-Python PDF 1.4 generator (`build_ats_resume_pdf`, verified text-extractable via `pypdf.PdfReader`), and role-specific suggestions requiring explicit student approval (`confirm=True`, else HTTP `400`).
   - **Sanitized Deterministic JD Matcher (`POST /career/jd-match`):** Strips `<script>`, HTML tags, and prompt-injection strings (`sanitize_untrusted_text`), compares Resume Builder or uploaded PDF + career profile against pasted JD (`45% Skills + 20% Keywords + 20% Relevant Projects + 15% Qualification & Completeness`), surfaces matched/missing skills & qualification gaps, and displays an explicit non-ATS-guarantee disclaimer.
   - **Project & Milestone Integration (`/career/projects/*`):** Imports `development_milestones` into `portfolio_projects` (duplicate-safe `409`), provides per-project documentation & interview-walkthrough guidance, and requires explicit student confirmation (`confirm=True`) before adding a project to a resume version.
   - **11-Domain Interview Practice Studio (`/career/interview-studio*`):** Expanded `interview_prep_service.py` with `Software Development`, `Project-Based`, `HR`, `Behavioral`, and `JAM & Communication` (35 curated rubric-backed questions total), written answer evaluation, 1–5 confidence tracking, improvement notes, weak-question reattempt queue, and explicit text-only disclaimer (no voice/facial evaluation claimed).
   - **Company-Specific Prep Planner (`/career/company-prep*`):** Derives skill gaps, verified Phase 4 DSA & Core CS curriculum links, student project talking points, and study-hour budgets from actual pasted JDs or linked applications/opportunities, clearly distinguishing role-based prep from company patterns and never fabricating company hiring rounds.
   - **Upgraded Applications, Opportunities, Readiness, AI Mentor & Dashboard:**
     - `applications` enforces `http/https` URLs, duplicate detection (`409 Conflict`), and `status_history` audit trail.
     - `GET /jobs/discover` adds `source` and `graduation_year` eligibility filters while keeping unavailable provider fallback graceful.
     - `compute_placement_readiness` dynamically re-normalizes active weights so disabled optional tracks (`dsa`, `development`) never penalize a student's readiness score.
     - `mentor_intelligence_service.py` answers all 6 career Q&A intents (resume readiness, missing job skills, interview prep, projects for resume, project architecture walkthrough, placement assessment priorities) deterministically from real DB data.
     - `GET /dashboard/today` returns compact `career_pulse` (upcoming deadlines, scheduled interviews, resume priority, saved opportunities, active company prep plans).
3. **Consolidated Career Hub Frontend (`CareerHubPanels.jsx`, `CareerHubPanels.css`, `ProfileHubPage.jsx`, `OpportunitiesHubPage.jsx`, `ApplicationsPage.jsx`, `InterviewsPage.jsx`, `DashboardPage.jsx`)**:
   - Preserved the exact 6+2 student-only sidebar and purple/white design system while organizing `My Profile` into 6 clean tabs, `Opportunities` into 4 tabs (adding `Company Prep`), `Interview Preparation` with `Practice Studio (11 Domains)`, and `Dashboard` with the compact `Career & Placement Pulse` card.

### Verification Results
- **Database Migration:** `alembic upgrade head` → `c8a4f2d19b30 (head)`.
- **Automated Backend Tests:** **75/75 passing** (`12.56s`), including 7 comprehensive Phase 6 integration suites in `backend/tests/test_career_consolidation.py` and all 68 Phase 1–5 regression tests intact.
- **Frontend Quality Gates:** ESLint **0 errors, 0 warnings**; Vite production build clean (`6.67s`).
- **Live Browser Verification (`1440×900` + `390×844` mobile):** Verified Dashboard Career Pulse, Career Overview, Resume Builder creation + explicit suggestion confirmation + live ATS preview + real `SDE_Intern_v1.pdf` (`1,962` bytes) export, JD Matcher deterministic scoring & disclaimer, Projects workspace, 11-domain Interview Practice Studio (`92/100` scored + reference explanation), 9-status Applications & Company Prep (`Atlassian` plan with verified links & disclaimer), AI Mentor career Q&A, mobile `390×844` stacking, and post-reload persistence — **0 browser console errors and 0 HTTP 4xx/5xx errors**.


---

## PlacementPath 2.0 — Phase 7: Full End-to-End Verification & Final Release Preparation

### Platform, Security & Performance Audit Results
1. **Repository & Dead Code Audit:**
   - Verified zero college/faculty remnants in active backend/frontend code (`/college/*` returns `404`).
   - Removed unreferenced legacy `frontend/src/RoadmapPage.jsx` (superseded by Phase 4 `PreparationHubPage.jsx`).
   - Updated `.github/workflows/ci.yml` to trigger on `restructure/v2.0` alongside `main` and `development/v1.1`.
   - Bumped backend FastAPI version (`backend/app/main.py`) and frontend package version (`frontend/package.json`) cleanly to `2.0.0`.
2. **Security Audit:**
   - OpenAPI authorization audit confirmed **147 of 156 HTTP endpoints (121 paths)** require JWT Bearer authentication (`get_current_user`); only the 9 expected auth/OAuth/health endpoints are public.
   - Full Git history secret scan (`git log --all -p`) returned **0 matches** for API keys, OAuth secrets, private keys, or database credentials.
   - Documented production limitations honestly in `SECURITY.md` and `DEPLOYMENT.md` (in-memory rate limiter single-process scope, local disk PDF storage, production CORS tightening, refresh-token/email verification roadmap).
3. **Actual Live API Latency Measurements (`http://localhost:8000`, warm requests):**
   - `GET /health`: `5.0 ms` · `GET /health/ready`: `9.7 ms` · `GET /dashboard/today`: `100.9 ms` · `GET /preparation/overview`: `12.7 ms` · `GET /progress/unified`: `22.6 ms` · `GET /career/overview`: `51.2 ms` · `GET /career/resumes`: `8.4 ms` · `GET /career/interview-studio`: `11.9 ms` · `GET /mentor/intelligence`: `53.2 ms` · `GET /mentor/weekly-review`: `54.7 ms` · `GET /readiness/overview`: `36.5 ms` · `GET /jobs/discover`: `15.9 ms` · `GET /applications`: `9.1 ms`.
4. **End-to-End Automated Verification:**
   - Added `backend/tests/test_e2e_student_journey.py` exercising the continuous 27-step student journey (registration → onboarding → daily plan budget & disabled-track exclusion → hashing concept + assisted/independent attempts without double counting → dev milestone → comm practice → AI Mentor chat/plan regen/weekly review → milestone import → resume builder + PDF export + JD match → interview studio → opportunity → application → readiness → re-login persistence → settings).
   - **Full Backend Suite:** **76/76 tests passing in 20.814s** (`OK`).
   - **Frontend Quality Gates:** ESLint **0 errors, 0 warnings**; Vite production build clean (`10.92s`, `placementpath-frontend@2.0.0`).
5. **Release Documentation Suite Completed:**
   - Updated `README.md`, `DEPLOYMENT.md`, `SECURITY.md`, `ROADMAP.md`, `DEVELOPMENT_LOG.md`, and created `CHANGELOG.md`, `PROJECT_EXPLANATION.md`, and `PILOT_PLAN.md`.
