# PlacementPath — Security & Privacy Architecture

## 1. Authentication & Session Security
- **Password Hashing:** Uses Argon2 (`pwdlib.PasswordHash.recommended()`) with automatic per-password salts. Plaintext passwords are never stored or logged.
- **JWT Access Tokens:** Signed with HS256 using `JWT_SECRET_KEY` (loaded strictly from environment variables), with mandatory `sub` and `exp` claims (`ACCESS_TOKEN_EXPIRE_MINUTES = 60`). Expired, malformed, or tampered tokens are rejected with `401 Unauthorized`.
- **Account Deactivation:** `get_current_user`, `POST /auth/login`, and OAuth login all check `user.is_active`; deactivated accounts are immediately blocked with `403 Forbidden`.
- **OAuth 2.0 Login Flow:** Uses short-lived, single-use hashed exchange codes (`oauth_login_codes`) bound to the browser session cookie. `SessionMiddleware` enforces `same_site="lax"` and automatically enables `https_only=True` when `ENVIRONMENT=production`.

---

## 2. Role-Based Access Control (RBAC) & Multi-Tenancy Matrix

| Capability / Resource | Student (`student`) | Faculty (`faculty`) | College Admin (`admin`) |
| --- | :---: | :---: | :---: |
| Own DSA, Skills, Roadmap, Resume, AI Chat, Mock Interviews, Jobs, Readiness | Full CRUD (strictly `user_id == current_user.id`) | Own student workspace only | Own student workspace only |
| College Enrollment & Privacy Toggle (`/college/my-enrollment*`) | Own enrollment only | Own enrollment only | Own enrollment only |
| Faculty Analytics, Task Assignment & CSV Export (`/college/faculty/*`) | **403 Forbidden** | Explicitly assigned `(batch_id, section_id)` in same `college_id` + consented students only | All batches in same `college_id` + consented students only |
| College Structure, Enrollments, Roles, Faculty Grants, Audit Logs (`/college/admin/*`) | **403 Forbidden** | **403 Forbidden** | Strictly scoped to `admin.college_id` |
| Cross-College Data Access | **Blocked** | **Blocked (403/404)** | **Blocked (403/404)** |

### Privilege Escalation Defenses
- Public registration (`POST /auth/register`) and OAuth account creation **always** hardcode `role="student"` and `college_id=None`.
- Profile updates (`PUT /settings/profile`) do not accept `role`, `college_id`, or `is_active`.
- College administrators cannot demote or deactivate themselves if they are the sole active administrator of their college.
- No public admin registration endpoint or hardcoded production admin password exists anywhere in the codebase.

---

## 3. Student Data Privacy Guarantees
- **Explicit Consent Control:** Every enrolled student has a `share_progress_with_faculty` toggle (`PATCH /college/my-enrollment/privacy`). Opting out immediately removes their individual record from faculty tables and CSV exports.
- **Strict Exclusion of Private Artifacts:** Faculty dashboards and CSV exports **never** receive or expose:
  - Uploaded PDF resume files or extracted resume text
  - AI Mentor chat sessions or messages
  - Mock interview verbatim answers
  - Student email addresses in CSV reports
  - Private job application notes or manual job imports
- **CSV Formula Injection Neutralization:** All string cells exported to CSV pass through `_csv_safe()`, prefixing leading `=`, `+`, `-`, `@`, `\t`, or `\r` characters with `'` to prevent spreadsheet formula execution.
- **Audit Logging:** All privileged actions (role changes, enrollments, department/batch/section creation, faculty scope grants/revocations, task assignments/deletions, CSV exports, and student privacy toggles) are written to `audit_logs` with actor identity, role, timestamp, and metadata.

---

## 4. Input Validation, File Upload & HTTP Hardening
- **SQL Injection Prevention:** 100% parameterized SQLAlchemy 2 ORM queries; zero raw string-interpolated SQL.
- **Resume PDF Upload Hardening (`backend/app/routers/portfolio.py`):**
  - Strips directory traversal characters from filenames.
  - Enforces `.pdf` extension, 10 MB bounded read (`413 Payload Too Large`), and `%PDF-` magic byte verification (`400 Bad Request`).
  - Stores files outside the repository in `~/.placementpath/resumes` (`chmod 0700` directory, `chmod 0600` files) using non-guessable `{user_id}_{uuid4}.pdf` filenames.
- **Rate Limiting (`backend/app/core/rate_limiter.py`):**
  - `POST /auth/login` (20 req / 5 min per IP+email) and `POST /auth/register` (10 req / 10 min per IP+email)
  - `POST /coding-profiles/{id}/sync` (30s per-profile cooldown)
  - `POST /assistant/chat` (20 req / 5 min per user)
  - `POST /resume-analyzer/analyze` (15 req / 10 min per user)
  - `POST /interviews/ai/sessions` & answer evaluation (15 / 40 req per 10 min)
  - `POST /jobs/sync` (5 req / 5 min per user)
- **HTTP Security Headers (`backend/app/main.py` & `frontend/nginx.conf`):**
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Permissions-Policy: camera=(), microphone=(), geolocation=()`
  - `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (API)
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains` (production)

---

## 5. Known Remaining Risks Before Public Production Launch
1. **In-Memory Rate Limiter:** Currently process-local (`SlidingWindowRateLimiter`). Multi-worker or multi-container production deployments should back rate limiting with Redis.
2. **JWT Storage & Refresh Rotation:** Access tokens expire after 60 minutes; adding HttpOnly refresh-token cookies and server-side token revocation would strengthen long-lived web sessions.
3. **Resume Object Storage:** Local disk storage (`~/.placementpath/resumes`) works on a single VM or persistent Docker volume, but should be migrated to encrypted S3/R2 buckets with presigned URLs for horizontal scaling.
4. **Email Verification & Password Reset:** Production rollout should add transactional email verification and password reset flows via an authorized SMTP/SES provider.
