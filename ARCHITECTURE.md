# PlacementPath — System Architecture

## 1. High-Level Overview

PlacementPath is a modular, multi-tenant full-stack web application built with **React 19 + Vite** on the frontend, **Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic** on the backend, and **PostgreSQL 16** as the relational and JSONB datastore.

```mermaid
flowchart LR
    subgraph Client["Browser (React 19 + Vite SPA)"]
        UI["Role-Aware UI\n(Student / Faculty / Admin)"]
        Lazy["Lazy-Loaded Route Chunks\n(Recharts, Lucide, Pages)"]
    end

    subgraph API["FastAPI Backend (Python 3.12)"]
        MW["Middleware\n(CORS, Session, Security Headers,\nStructured Logging)"]
        Auth["Auth & RBAC Layer\n(JWT HS256, Argon2, OAuth 2.0,\nRole + College Scope Guards)"]
        RL["Sliding-Window Rate Limiter"]
        Services["Deterministic Analytics & Domain Services\n(DSA, Resume PDF, Mock Rubric,\nJob Matching, Readiness, College Reports)"]
        AIMod["Modular AI Provider Adapter\n(Deterministic Fallback | Gemini | OpenAI)"]
        JobsExt["Permitted External APIs\n(LeetCode GraphQL, Remotive,\nArbeitnow, Optional Adzuna)"]
    end

    subgraph Storage["Persistence Layer"]
        PG[("PostgreSQL 16\n(25+ Normalized Tables + JSONB)")]
        FS["Private Local Resume Storage\n(~/.placementpath/resumes, chmod 0700/0600)"]
    end

    UI --> Lazy
    UI -->|"HTTPS / REST + Bearer JWT"| MW
    MW --> Auth
    Auth --> RL
    RL --> Services
    Services --> AIMod
    Services --> JobsExt
    Services --> PG
    Services --> FS
```

---

## 2. Backend Layered Design (`backend/app/`)

| Layer | Directory | Responsibility |
| --- | --- | --- |
| **Entry & Middleware** | `app/main.py` | Registers routers, CORS, SessionMiddleware (`https_only` in production), HTTP security headers, structured latency logging, `/health` & `/health/ready`, and safe global 500 handling. |
| **Core Security** | `app/core/` | Argon2 password hashing & JWT HS256 (`security.py`), RBAC & college-membership dependencies (`dependencies.py`), OAuth helpers (`oauth.py`), thread-safe sliding-window rate limiter (`rate_limiter.py`). |
| **ORM Models** | `app/models/` | SQLAlchemy 2 declarative models with PostgreSQL `CHECK`, `UNIQUE`, `JSONB`, cascade foreign keys, and indexes. All schema changes flow through Alembic (`backend/alembic/versions/`). |
| **Schemas** | `app/schemas/` | Strict Pydantic v2 request/response contracts with field constraints, `EmailStr`, `HttpUrl`, and `Literal` enums. |
| **Domain Services** | `app/services/` | Deterministic analytics engines (`dsa_analytics_service.py`, `resume_analyzer_service.py`, `interview_prep_service.py`, `job_discovery_service.py`, `readiness_service.py`, `college_service.py`) and external adapters (`leetcode_service.py`, `ai_provider_service.py`, `job_provider_service.py`). |
| **HTTP Routers** | `app/routers/` | Thin FastAPI endpoints enforcing authentication, RBAC, ownership, rate limits, pagination, and audit logging. |

---

## 3. Core Database Domain Model

```mermaid
erDiagram
    COLLEGES ||--o{ DEPARTMENTS : contains
    DEPARTMENTS ||--o{ ACADEMIC_BATCHES : has
    ACADEMIC_BATCHES ||--o{ SECTIONS : splits_into
    COLLEGES ||--o{ USERS : affiliates
    USERS ||--o| STUDENT_ENROLLMENTS : enrolled_in
    USERS ||--o{ FACULTY_ASSIGNMENTS : authorized_for
    ACADEMIC_BATCHES ||--o{ FACULTY_ASSIGNED_TASKS : receives
    FACULTY_ASSIGNED_TASKS ||--o{ STUDENT_TASK_COMPLETIONS : tracks
    COLLEGES ||--o{ AUDIT_LOGS : records

    USERS ||--o{ DSA_PROBLEMS : tracks
    USERS ||--o| DSA_TARGETS : configures
    USERS ||--o{ CODING_PROFILES : links
    USERS ||--o{ SKILLS : tracks
    USERS ||--o{ ROADMAP_TASKS : plans
    USERS ||--o{ AI_CHAT_SESSIONS : chats
    USERS ||--o{ RESUME_ANALYSES : versions
    USERS ||--o{ MOCK_INTERVIEW_SESSIONS : practices
    USERS ||--o{ APPLICATIONS : applies
    USERS ||--o{ SAVED_OPPORTUNITIES : bookmarks
    USERS ||--o{ READINESS_SNAPSHOTS : records
```

### Schema Governance
- **100% Alembic-managed:** Every feature phase added an explicitly reviewed migration (`2147333e20c7` → `47f55594ee2d` → `49e07ea1a4c3` → `b7238f3e97c9` → `1da484fd4ea4` → `49863249564f` → `365bdd53e69b` → `c48c7f0759fc` → `0f78513ddeff`).
- **Database-level invariants:** PostgreSQL `CHECK` constraints enforce valid enums (`role`, `status`, `difficulty`, `work_mode`, `task_type`), score bounds (`0..100`), non-blank names/titles, and target sums (`target_easy_pct + target_medium_pct + target_hard_pct = 100`).

---

## 4. Key Architectural Decisions

### A. Deterministic-First Intelligence + Modular AI Provider
All measurable metrics (DSA topic mastery, spaced repetition intervals, skill gap alignment, resume compatibility scores, mock interview 3-part rubric scores, job match percentages, and 7-pillar Placement Readiness scores) are computed **deterministically** from real PostgreSQL data. The `AIProvider` interface (`GeminiProvider`, `OpenAICompatibleProvider`, `DeterministicFallbackProvider`) is strictly isolated to optional natural-language coaching. When no API key is configured—as in the current deployment—PlacementPath runs seamlessly in **zero-cost deterministic fallback mode**.

### B. Multi-Tenant College Isolation & Privacy-by-Design
- Every privileged college table carries a `college_id` foreign key; admin and faculty endpoints validate `record.college_id == actor.college_id`.
- Faculty coordinators can ONLY access students whose `(batch_id, section_id)` matches an explicit row in `faculty_assignments` **and** whose `student_enrollments.share_progress_with_faculty` is `true`.
- Private student artifacts (PDF resume bytes, AI chat logs, mock interview transcripts, personal application notes) are excluded by construction from all faculty DTOs and CSV exports.

### C. Frontend Performance & Code Splitting
- `frontend/vite.config.js` splits vendor libraries into `vendor-react`, `vendor-icons`, and `vendor-charts`.
- `frontend/src/App.jsx` lazy-loads all 16 secondary modules via `React.lazy` + `Suspense`, reducing the initial application bundle to **66.86 kB** (`18.56 kB` gzip) with zero Vite chunk-size warnings.
