# PlacementPath 2.0 — Deployment & Operations Guide

## 1. Supported Runtime Architectures
PlacementPath 2.0 supports both **ARM64** (Windows 11 ARM64 + WSL2 Ubuntu, Apple Silicon, AWS Graviton) and **AMD64** Linux servers. Both `backend/Dockerfile` and `frontend/Dockerfile` use multi-arch base images (`python:3.12-slim`, `node:20-alpine`, `nginx:1.27-alpine`, `postgres:16-alpine`), and ATS PDF generation uses pure Python with zero native binary dependencies.

---

## 2. Production Environment Variables

Configure these variables via your hosting provider's encrypted secret manager (or a local, gitignored `.env` file). **Never commit `.env` files to Git.**

### Backend (`backend/.env.example`)
| Variable | Required | Recommended Production Value |
| --- | :---: | --- |
| `ENVIRONMENT` | Yes | `production` (enables HSTS, `https_only` OAuth session cookies, disables public `/docs` & `/redoc`) |
| `LOG_LEVEL` | No | `INFO` (structured per-request latency & status logging) |
| `FRONTEND_ORIGIN` | Yes | Exact HTTPS origin of the frontend (e.g., `https://placementpath.example.com`) — never `*` |
| `DATABASE_URL` | Yes | `postgresql+psycopg://<user>:<strong-password>@<host>:5432/<db>?sslmode=require` |
| `JWT_SECRET_KEY` | Yes | Cryptographically random 64-hex secret (`openssl rand -hex 32`) |
| `SESSION_SECRET_KEY` | Yes | Cryptographically random 96-hex secret (`openssl rand -hex 48`, minimum 64 chars enforced at startup) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Optional | Google Cloud Console OAuth 2.0 credentials |
| `GOOGLE_REDIRECT_URI` | Optional | `https://api.placementpath.example.com/auth/google/callback` |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | Optional | GitHub OAuth App credentials |
| `GITHUB_REDIRECT_URI` | Optional | `https://api.placementpath.example.com/auth/github/callback` |
| `AI_PROVIDER` | No | `auto` (deterministic fallback when no key set) or `fallback` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Optional | Server-side Google AI Studio key (never exposed to frontend) |
| `OPENAI_API_KEY` / `OPENAI_API_BASE` / `OPENAI_MODEL` | Optional | Server-side OpenAI-compatible API credentials |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | Optional | Official Adzuna India API credentials |

### Frontend (`frontend/.env.example`)
| Variable | Required | Production Value |
| --- | :---: | --- |
| `VITE_API_BASE_URL` | Yes (build-time) | Exact HTTPS origin of the FastAPI backend (e.g., `https://api.placementpath.example.com`) |

---

## 3. Production Startup & Build Procedures

### Backend Startup (Non-Docker VM / Container)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir -r requirements.txt

# 1. Always review & apply database migrations BEFORE starting workers
alembic current
alembic upgrade head

# 2. Start Uvicorn (single worker if using in-memory rate limiter; add Redis before scaling workers)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
```

### Frontend Production Build
```bash
cd frontend
npm ci --no-audit --no-fund
VITE_API_BASE_URL="https://api.placementpath.example.com" npm run build
# Serve frontend/dist/ via Nginx (frontend/nginx.conf) or CDN with SPA fallback to /index.html
```

### Docker Compose (Self-Hosted)
```bash
docker compose up --build -d
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/health/ready
```

---

## 4. HTTPS, CORS & OAuth Checklist
1. **TLS Termination:** Place HTTPS termination (Nginx + Let's Encrypt, Cloudflare, or managed load balancer) in front of both frontend and backend. Set `ENVIRONMENT=production` so `Strict-Transport-Security` and `https_only` session cookies activate automatically.
2. **Production CORS:** Remove development `localhost` origins or restrict `FRONTEND_ORIGIN` to the exact deployed HTTPS domain before public launch.
3. **OAuth Callbacks:** Register exact production HTTPS callback URLs (`/auth/google/callback`, `/auth/github/callback`) in Google Cloud Console and GitHub Developer Settings.

---

## 5. PostgreSQL Backup, Recovery & Rollback Procedures

### Daily Logical Backup (`pg_dump`)
```bash
pg_dump -U placementpath -h <db-host> -F c -f placementpath_$(date +%F).dump placementpath
```
Store `.dump` files in encrypted off-host storage — never inside the Git repository.

### Restore (`pg_restore`)
```bash
pg_restore -U placementpath -h <db-host> -d placementpath --clean --if-exists placementpath_2026-12-28.dump
```

### Deployment Rollback Procedure
1. **Application Rollback:** Redeploy the previous known-good container tag or Git commit (e.g., `git checkout <previous-verified-sha>`).
2. **Database Migration Rollback (Only if needed):** Because all PlacementPath 2.0 migrations (`2685ae4f59b6` → `7b42c9e1a308` → `9e31f4a2b710` → `c8a4f2d19b30`) are strictly additive, rolling back application code by 1 minor version is safe without dropping columns. If a full schema revert is required, take a fresh `pg_dump` first, then run `alembic downgrade <target_revision>` and verify `/health/ready`.

---

## 6. Health Checks & Logging
- **Liveness:** `GET /health` → returns `{"status":"ok","version":"2.0.0","environment":"...","ai_provider_mode":"..."}`.
- **Readiness:** `GET /health/ready` → executes `SELECT 1` against PostgreSQL; returns `503` if the database is unreachable.
- **Structured Request Logging:** Every request logs `method`, `path`, `status`, and `duration_ms` without logging authorization headers, passwords, or request bodies. Forward stdout/stderr logs to your host's log aggregator with 30-day retention.

---

## 7. Hosting Options Evaluation (No Mandatory Paid Services)

> **Important:** Cloud providers periodically revise free-tier limits, sleep policies, and credit-card requirements. Always verify current pricing and quotas directly with the provider before provisioning.

| Layer | Candidate Providers | Considerations & Limitations |
| --- | --- | --- |
| **Static Frontend** | Cloudflare Pages, Vercel, Netlify | Automatic HTTPS & CDN; configure SPA rewrite (`/* -> /index.html`) and build-time `VITE_API_BASE_URL`. |
| **FastAPI Backend** | Render, Railway, Fly.io, Oracle Cloud / VPS | Low-cost or hobby tiers may sleep after idle periods (30–50s cold starts) and use ephemeral disks — attach a persistent volume or migrate uploaded PDFs to S3/R2 before public users upload files. |
| **PostgreSQL 16** | Neon, Supabase, Render Postgres, Self-hosted Postgres | Verify active storage caps, compute hours, and connection-pool limits; enable automated daily snapshots. |
| **Optional AI Provider** | None (Deterministic `$0`), Google AI Studio (Gemini), OpenAI-compatible | Platform operates 100% deterministically with zero AI spend unless you choose to supply an API key. |

---

## 8. CI/CD Pipeline
[`.github/workflows/ci.yml`](.github/workflows/ci.yml) triggers on pushes and pull requests to `main`, `development/v1.1`, and `restructure/v2.0`, running:
1. Ephemeral PostgreSQL 16 + `alembic upgrade head` + full backend `unittest` suite (`76` tests).
2. Frontend `npm run lint` (`0` error gate) + `npm run build`.
