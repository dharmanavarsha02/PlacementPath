# PlacementPath — Deployment & Operations Guide

## 1. Supported Runtime Architectures
PlacementPath is designed for both **ARM64** (e.g., Windows 11 ARM64 + WSL2 Ubuntu on Snapdragon, Apple Silicon, AWS Graviton) and **AMD64** Linux servers. Both `backend/Dockerfile` and `frontend/Dockerfile` use official multi-arch base images (`python:3.12-slim`, `node:20-alpine`, `nginx:1.27-alpine`, `postgres:16-alpine`).

---

## 2. Production Environment Variables

Create a root `.env` file for Docker Compose (or configure environment variables directly in your cloud host). **Never commit `.env` to Git.**

| Variable | Required | Recommended Production Value |
| --- | --- | --- |
| `ENVIRONMENT` | Yes | `production` (enables HSTS, `https_only` cookies, disables public `/docs` & `/redoc`) |
| `LOG_LEVEL` | No | `INFO` |
| `FRONTEND_ORIGIN` | Yes | Exact HTTPS origin of your frontend (e.g., `https://placementpath.example.com`) |
| `VITE_API_BASE_URL` | Yes (build arg) | Exact HTTPS origin of your backend API (e.g., `https://api.placementpath.example.com`) |
| `POSTGRES_DB` | Yes | `placementpath` |
| `POSTGRES_USER` | Yes | Non-default database username |
| `POSTGRES_PASSWORD` | Yes | Strong 32+ char random password |
| `DATABASE_URL` | Yes (backend) | `postgresql+psycopg://<user>:<pass>@<host>:5432/<db>` |
| `JWT_SECRET_KEY` | Yes | Cryptographically random 64-hex string (`openssl rand -hex 32`) |
| `SESSION_SECRET_KEY` | Yes | Cryptographically random 64+ char string (`openssl rand -hex 48`) |
| `AI_PROVIDER` | No | `auto` (runs deterministic fallback until an AI key is set) or `fallback` |
| `GEMINI_API_KEY` | Optional | Google AI Studio key to enable optional Gemini coaching |
| `OPENAI_API_KEY` | Optional | OpenAI-compatible API key |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | Optional | Official Adzuna India API credentials |

---

## 3. Running with Docker Compose

```bash
# 1. Generate required secrets locally into .env (never commit .env)
#    Include POSTGRES_PASSWORD, JWT_SECRET_KEY, SESSION_SECRET_KEY, FRONTEND_ORIGIN, VITE_API_BASE_URL

# 2. Build and start PostgreSQL 16, FastAPI backend (auto-applies Alembic migrations), and Nginx frontend
docker compose up --build -d

# 3. Verify backend health & database readiness
curl http://localhost:8000/health
curl http://localhost:8000/health/ready
```

---

## 4. Bootstrapping a College Administrator (No Public Admin Signup)

PlacementPath intentionally disables public admin/faculty registration. To bootstrap the first college administrator on a deployed server:

1. Register the operator account normally via the UI (`role="student"`).
2. Run the operator CLI inside the backend container or `.venv`:
```bash
python scripts/promote_admin.py \
  --email coordinator@college.edu \
  --college-code MY-COLLEGE \
  --college-name "My Engineering College"
```
This creates the college (if needed), assigns `role="admin"`, and records a `cli_bootstrap_admin` entry in `audit_logs`.

---

## 5. PostgreSQL Backup & Restoration

### Automated Daily Backup (`pg_dump`)
```bash
# Local or WSL2 PostgreSQL
pg_dump -U placementpath -h localhost -F c -f placementpath_$(date +%F).dump placementpath

# Docker Compose PostgreSQL
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -F c "$POSTGRES_DB" > placementpath_$(date +%F).dump
```
Store `.dump` files in encrypted off-host storage (never inside the Git repository; `*.dump` and `*.sql` are gitignored).

### Restoration (`pg_restore`)
```bash
# Create a clean target database first, then restore:
pg_restore -U placementpath -h localhost -d placementpath --clean --if-exists placementpath_2026-12-26.dump
```

---

## 6. Configuring a Real AI Provider Securely (Optional)

PlacementPath currently runs in **zero-cost deterministic fallback mode** (`active_provider: deterministic_fallback`). To optionally enable live LLM coaching without changing any code:
1. Obtain an API key from Google AI Studio (`GEMINI_API_KEY`) or an OpenAI-compatible provider (`OPENAI_API_KEY` + `OPENAI_API_BASE`).
2. Add the key **only** to `backend/.env` (or your host's encrypted secret manager) and set `AI_PROVIDER=auto` (or `gemini` / `openai_compatible`).
3. Restart the backend and inspect `GET /health` → `ai_provider_mode` confirms which provider is active without exposing credentials.
4. If the external provider times out or hits quota limits, PlacementPath automatically falls back to deterministic responses without crashing user workflows.

---

## 7. CI/CD Pipeline (GitHub Actions)
[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs automatically on pushes and pull requests to `main` and `development/v1.1`:
1. **`backend-tests`**: Spins up an ephemeral PostgreSQL 16 container, applies `alembic upgrade head`, and runs all automated tests (`python -m unittest discover -s tests -v`).
2. **`frontend-checks`**: Installs frontend dependencies, runs `npm run lint` (0-error gate), and runs `npm run build`.

---

## 8. Free & Affordable Hosting Options (Honest Comparison)

| Component | Recommended Option | Free / Low-Cost Tier | Key Limitations to Know |
| --- | --- | --- | --- |
| **Frontend (Static SPA)** | Cloudflare Pages or Vercel | Free tier with automatic HTTPS & global CDN | Requires setting `VITE_API_BASE_URL` at build time and SPA fallback redirect to `index.html`. |
| **Backend (FastAPI)** | Render Web Service, Railway, or Fly.io | Free / ~\$5–7/mo starter container | Free tiers spin down after inactivity (cold start 30–50s) and have ephemeral disks—uploaded resumes **must** use a persistent volume or S3/R2 object storage before production launch! |
| **Database (PostgreSQL 16)** | Neon, Supabase, or Render Managed Postgres | Free starter tier (0.5–1 GB storage) | Connection limits & storage caps on free tiers; upgrade before a full college-wide pilot (>200 concurrent students). |

> **Pre-Production Checklist:** Before deploying to real students on the public internet, put HTTPS/TLS termination in front of both frontend and backend, replace local filesystem resume storage with encrypted object storage (S3/Cloudflare R2) if running stateless containers, and move the in-memory sliding-window rate limiter to Redis if scaling to multiple backend workers.
