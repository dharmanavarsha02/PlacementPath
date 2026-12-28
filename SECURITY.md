# PlacementPath 2.0 — Security & Privacy Architecture

## 1. Authentication & Session Controls
- **Password Hashing:** Argon2 via `pwdlib.PasswordHash.recommended()` with per-password salts; plaintext passwords are never stored, returned, or logged.
- **JWT Authentication:** HS256 access tokens signed with server-only `JWT_SECRET_KEY`, carrying mandatory `sub` and `exp` claims (`ACCESS_TOKEN_EXPIRE_MINUTES = 60`). Expired, malformed, or tampered tokens return `401 Unauthorized`.
- **Deactivated Accounts:** `get_current_user`, `POST /auth/login`, and OAuth sign-in reject inactive accounts (`403 Forbidden`).
- **OAuth 2.0 Login Exchange:** Uses single-use, hashed short-lived exchange codes (`oauth_login_codes`) bound to `SessionMiddleware` (`same_site="lax"`, `https_only=True` when `ENVIRONMENT=production`, minimum 64-char `SESSION_SECRET_KEY` enforced on boot).

---

## 2. Authorization & Student Data Isolation
PlacementPath 2.0 is a **student-only platform** (all V1.1 college/faculty/admin endpoints and RBAC code were removed in Phase 2; `/college/*` returns `404 Not Found`).

- **API Coverage Audit (Phase 7):** Out of **156 HTTP endpoints across 121 paths**, **147 endpoints** enforce `Depends(get_current_user)`. Only **9 endpoints** are public: `POST /auth/register`, `POST /auth/login`, `POST /auth/oauth/exchange`, `GET /auth/google/{login,callback}`, `GET /auth/github/{login,callback}`, `GET /health`, and `GET /health/ready`.
- **Per-Student Ownership:** Every query on daily tasks, coding attempts, preparation progress, AI chat sessions, resume versions, PDF downloads/exports, portfolio projects, applications, interview attempts, and company prep plans filters strictly by `user_id == current_user.id`. Cross-student access attempts return `404 Not Found` without leaking resource existence (verified in automated isolation tests).

---

## 3. Input Validation, XSS, SQLi & File Upload Hardening
- **SQL Injection Defense:** 100% parameterized SQLAlchemy 2 ORM queries; zero string-interpolated SQL.
- **XSS & Malicious Job Description Sanitization:** `sanitize_untrusted_text()` strips `<script>` blocks, HTML/SVG tags, and `javascript:` payloads before JD matching or company prep processing, and returns an explicit `sanitization_notice`. React auto-escapes rendered text throughout the frontend (zero `dangerouslySetInnerHTML` on student/JD inputs).
- **Safe External URL Validation:** Pydantic validators on applications, portfolio links, project repositories, and custom tasks strictly enforce `http://` or `https://` with valid hosts, rejecting `javascript:`, `data:`, and `file:` URIs (`422`).
- **Uploaded Resume PDF Hardening (`backend/app/routers/portfolio.py`):**
  - Strips directory traversal characters from filenames.
  - Enforces `.pdf` extension, 10 MB hard limit (`413`), and `%PDF-` magic-byte check (`400`).
  - Stores files outside the repo in `~/.placementpath/resumes` (`chmod 0700` dir, `chmod 0600` files) using `{user_id}_{uuid4().hex}.pdf` filenames and serves downloads with `X-Content-Type-Options: nosniff` and `Cache-Control: private, no-store`.

---

## 4. AI Safety, Prompt-Injection Defense & Privacy Consent
- **Prompt-Injection Resistance:** `_detect_prompt_injection()` blocks system-override, secret-exfiltration, database-mutation, and cross-student access prompts before any external LLM is called.
- **PII Minimization:** Outbound external AI prompts exclude student email addresses, passwords, tokens, and personal identifiers.
- **Explicit External AI Resume Consent:** `portfolios.external_ai_resume_consent` defaults to `false`; sensitive resume content is kept local & deterministic unless the student explicitly opts in.
- **Human-in-the-Loop Mutations:** AI chat responses, resume suggestions, Stage 6 DSA solutions, and adding projects to resumes **never** mutate student records silently — each requires explicit confirmation (`confirm=true` / `explicit_solution_confirmed=true`, returning `HTTP 400` otherwise). PlacementPath never auto-submits job applications or contacts recruiters.
- **Zero Hardcoded Secrets:** Verified across the working tree and full Git history (`git log --all -p` secret scan returned `0` matches).

---

## 5. Rate Limiting & HTTP Security Headers
- **HTTP Security Headers (`backend/app/main.py`):** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, API `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`, and production `Strict-Transport-Security`.
- **Per-User / Per-IP Rate Limits (`backend/app/core/rate_limiter.py`):**
  - Auth: `POST /auth/login` (`20/5m`), `POST /auth/register` (`10/10m`)
  - AI Mentor: chat (`30/10m`), daily plan (`25/10m`), DSA guidance (`40/10m`)
  - Career Hub: PDF export (`30/10m`), resume suggestions (`25/10m`), JD match (`25/10m`), interview attempts (`40/10m`), company prep (`25/10m`)
  - External feeds: LeetCode sync (`30s` per-profile cooldown), job feed sync (`5/5m`)

---

## 6. Documented Production Limitations (Must Address Before Public Scale)
1. **In-Memory Rate Limiter Limitation:** `SlidingWindowRateLimiter` stores counters in process memory. Under multi-worker Uvicorn/Gunicorn or horizontally scaled containers, limits are per-process and reset on restart. **Production mitigation:** swap in a Redis-backed sliding-window or token-bucket store before running >1 backend worker.
2. **Local Disk Resume Storage:** Local `~/.placementpath/resumes` storage is single-host only; migrate to encrypted S3/Cloudflare R2 with presigned URLs for stateless cloud deployments.
3. **Session Token Lifecycle:** Access tokens expire in 60 minutes; adding HttpOnly refresh-token rotation, server-side revocation on logout, email verification, and password-reset flows is recommended prior to open public launch.
4. **Production CORS Tightening:** `backend/app/main.py` includes `localhost:5173`/`5174` fallback origins alongside `FRONTEND_ORIGIN` for dev ergonomics; restrict exclusively to `FRONTEND_ORIGIN` when `IS_PRODUCTION` is true before public internet deployment.
