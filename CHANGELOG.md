# Changelog — PlacementPath

All notable changes for **PlacementPath 2.0** (`restructure/v2.0`, branched from `development/v1.1` at tag `v1.1-pre-restructure`).

---

## [2.0.0] — PlacementPath 2.0 Complete Product Restructuring (Phases 1–7)

### Removed / Simplified (Phase 2)
- Converted PlacementPath into a focused **student-only** preparation platform by removing all college, faculty, and administrator routes (`/college/*`), institutional dashboards, RBAC dependencies, and dead legacy code (`pages.jsx`, `RoadmapPage.jsx`).
- Replaced the crowded 15+ item sidebar with a clean, responsive **6 Main + 2 Secondary** student navigation structure (`Dashboard`, `My Preparation`, `My Progress`, `Interview Preparation`, `Opportunities`, `My Profile` + `AI Mentor`, `Settings`).
- Preserved all existing student accounts and records with a verified pre-restructure PostgreSQL backup.

### Added — Onboarding & Action-Oriented Dashboard (Phase 3)
- 5-step **Student Onboarding Wizard** (Academic Profile, Career Goals, Current Skills, Optional External Profiles, Study Availability & Enabled Tracks) with non-blocking resumption for existing users.
- Redesigned **Dashboard** into an above-the-fold **Daily Preparation Command Centre** with strict daily study-time budget caps, verified external resource URLs (`Start ↗`), `Done` / `Reschedule` / `Skip` actions, inline `Customize Plan`, and clear separation of manual vs. externally synced coding progress.
- Moved weekly activity charts into **My Progress** and backend health diagnostics into **Settings**.

### Added — Unified 6-Track Preparation & Spaced Repetition (Phase 4)
- Curated 6-track curriculum (`preparation_curriculum.py`): 17-topic DSA roadmap with 55 direct-linked LeetCode/HackerRank/GeeksforGeeks problems, 14 Aptitude topics (IndiaBix), 8 Development paths + custom milestones, 10 prerequisite-ordered AI & Tech paths, 4 Core CS subjects, and 6 Communication topics + reflection logs.
- Granular 6-state coding attempt tracking (`coding_problem_attempts`) preserving full attempt history without double-counting unique solves.
- Automated spaced-repetition scheduling (`1d` after viewing solution, `3d` after hints, `7d → 14d → 30d → 60d` after independent solves) and transparent 4-factor topic mastery.
- Bi-directional Dashboard ↔ My Preparation ↔ My Progress synchronization.

### Added — AI Mentor Central Intelligence (Phase 5)
- Unified Student Intelligence Engine (`/mentor/*`) aggregating real stored progress across all modules.
- **Intelligent Daily Planner** with `Standard`, `Light Day (<= 45 min)`, and `Exam Period (<= 30 min)` study modes, per-task recommendation explanations, and completed-task preservation during Dashboard sync.
- **Context-Aware AI Mentor Chat** with structured `Recorded Facts` vs. `Recommended Next Steps` & `Action Links`, session memory, PII stripping, prompt-injection defense, and automatic deterministic fallback.
- **6-Stage Progressive Guided DSA Coach** (`Understand → Concept → Small Hint → Approach → Pseudocode → Solution`) with server-enforced explicit Stage 6 confirmation (`HTTP 400` without confirmation) and strict isolation from verified attempt records (`dsa_guidance_logs`).
- Honest **Weekly Performance Review** omitting fabricated improvement percentages when prior-week history is absent.

### Added — Career Preparation Consolidation (Phase 6)
- **Career Overview & Inline Profile Editor** inside `My Profile` with explicit External AI Resume Consent (`external_ai_resume_consent`).
- **Intelligent ATS Resume Builder** (`resume_builder_versions`) with 3 ATS templates (`Classic ATS`, `Modern Clean`, `Compact Technical`), section ordering, multi-version management, real-time preview, pure-Python multi-page **PDF export** (`build_ats_resume_pdf`), and role-specific suggestions gated behind explicit student approval.
- **Sanitized Deterministic JD Matcher** (`POST /career/jd-match`) comparing Resume Builder versions or uploaded PDFs against pasted job descriptions with HTML/prompt-injection stripping and transparent non-ATS-guarantee framing.
- **Development Milestone → Portfolio → Confirmed Resume Integration** (`portfolio_projects` upgraded with tech stack, architecture, challenges, and verified metrics).
- **11-Domain Interview Practice Studio** (`interview_question_attempts`) adding Software Development, Project-Based, HR, Behavioral, and JAM & Communication with 1–5 confidence ratings and weak-question reattempt queues.
- **9-Status Application Tracker** with `status_history` audit trail, duplicate prevention (`409`), safe URL enforcement, and **Honest Company-Specific Preparation Planner** (`company_prep_plans`).
- Track-aware **Placement Readiness** (re-normalizing active weights so disabled optional tracks never penalize students) and compact **Dashboard Career & Placement Pulse**.

### Verified & Hardened — Final Release Preparation (Phase 7)
- Added continuous 27-step E2E student journey regression test (`backend/tests/test_e2e_student_journey.py`); **76/76 backend tests passing**.
- Updated GitHub Actions CI to include `restructure/v2.0`, bumped API & frontend versions to `2.0.0`, and removed unreferenced legacy `RoadmapPage.jsx`.
- Completed security audit (`147/156` endpoints JWT-protected, zero secrets in Git history), live 13-endpoint latency benchmark (`2.5–100.9 ms`), 4-viewport responsive browser QA (`1440×900`, `1280×720`, `768×1024`, `390×844`), and release documentation (`README.md`, `PROJECT_EXPLANATION.md`, `PILOT_PLAN.md`, `DEPLOYMENT.md`, `SECURITY.md`).
