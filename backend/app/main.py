
import logging
import os
from pathlib import Path
import time

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from app.database import get_db
from app.services.ai_provider_service import get_provider_status


# ==========================================
# DATABASE MODELS
# ==========================================

from app.models.user import User
from app.models.dsa_problem import DSAProblem
from app.models.dsa_completion import DSACompletion
from app.models.skill import Skill
from app.models.roadmap_task import RoadmapTask
from app.models.application import Application
from app.models.interview_question import InterviewQuestion
from app.models.interview_progress import InterviewProgress
from app.models.portfolio import Portfolio, Project, Certification
from app.models.user_settings import UserSettings
from app.models.daily_task import DailyTask
from app.models.activity import Activity
from app.models.oauth_identity import OAuthIdentity
from app.models.coding_profile import CodingProfile
from app.models.dsa_target import DSATarget
from app.models.ai_chat import AIChatSession, AIChatMessage
from app.models.resume_analysis import ResumeAnalysis
from app.models.mock_interview import MockInterviewSession, MockInterviewAnswer
from app.models.job_opportunity import JobOpportunity, SavedOpportunity
from app.models.readiness_snapshot import ReadinessSnapshot
from app.models.student_profile import StudentProfile
from app.models.career import ResumeBuilderVersion, InterviewQuestionAttempt, CompanyPrepPlan


# ==========================================
# API ROUTERS
# ==========================================

from app.routers.auth import router as auth_router
from app.routers.oauth import router as oauth_router
from app.routers.dsa import router as dsa_router
from app.routers.skill import router as skill_router
from app.routers.roadmap import router as roadmap_router
from app.routers.application import router as application_router
from app.routers.interview import router as interview_router
from app.routers.portfolio import router as portfolio_router
from app.routers.settings import router as settings_router
from app.routers.daily_task import router as daily_task_router
from app.routers.activity import router as activity_router
from app.routers.coding_profile import router as coding_profile_router
from app.routers.dsa_analytics import router as dsa_analytics_router
from app.routers.ai_assistant import router as ai_assistant_router
from app.routers.resume_analyzer import router as resume_analyzer_router
from app.routers.mock_interview import router as mock_interview_router
from app.routers.job_opportunity import router as job_opportunity_router
from app.routers.readiness import router as readiness_router
from app.routers.onboarding import router as onboarding_router
from app.routers.preparation import router as preparation_router
from app.routers.mentor import router as mentor_router
from app.routers.career import router as career_router


# ==========================================
# DATABASE MIGRATIONS
# ==========================================

# Database schema is managed by Alembic.
# Run "alembic upgrade head" when applying
# reviewed database migrations.


# ==========================================
# FASTAPI APPLICATION
# ==========================================

ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()
IS_PRODUCTION = ENVIRONMENT == "production"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("placementpath.api")

app = FastAPI(
    title="PlacementPath API",
    version="1.2.0",
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
)


@app.middleware("http")
async def security_headers_and_logging_middleware(request: Request, call_next):
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal server error occurred."},
        )

    duration_ms = round((time.perf_counter() - started) * 1000, 1)
    logger.info(
        "request method=%s path=%s status=%s duration_ms=%.1f",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()",
    )
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'",
        )
    if IS_PRODUCTION:
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )
    return response


# ==========================================
# OAUTH SESSION CONFIGURATION
# ==========================================

session_secret = os.getenv("SESSION_SECRET_KEY")

if not session_secret or len(session_secret) < 64:
    raise RuntimeError(
        "SESSION_SECRET_KEY is missing or invalid"
    )

app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    session_cookie="placementpath_oauth_session",
    max_age=600,
    same_site="lax",
    https_only=IS_PRODUCTION,
)


# ==========================================
# CORS CONFIGURATION
# ==========================================

frontend_origin = os.getenv(
    "FRONTEND_ORIGIN",
    "http://localhost:5173"
)

origins = list(set([
    frontend_origin,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174"
]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
def health_check():
    provider = get_provider_status()
    return {
        "status": "ok",
        "message": "PlacementPath backend is running",
        "version": app.version,
        "environment": ENVIRONMENT,
        "ai_provider_mode": provider.active_provider,
    }


@app.get("/health/ready")
def readiness_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.error("Readiness check failed: database unreachable")
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable",
        )
    return {
        "status": "ready",
        "database": "connected",
        "version": app.version,
    }


# ==========================================
# REGISTER ALL ROUTERS
# ==========================================

app.include_router(auth_router)

app.include_router(oauth_router)

app.include_router(dsa_router)

app.include_router(skill_router)

app.include_router(roadmap_router)

app.include_router(application_router)

app.include_router(interview_router)

app.include_router(portfolio_router)

app.include_router(settings_router)

app.include_router(daily_task_router)

app.include_router(activity_router)

app.include_router(coding_profile_router)

app.include_router(dsa_analytics_router)

app.include_router(ai_assistant_router)

app.include_router(resume_analyzer_router)

app.include_router(mock_interview_router)

app.include_router(job_opportunity_router)

app.include_router(readiness_router)

app.include_router(onboarding_router)

app.include_router(preparation_router)

app.include_router(mentor_router)

app.include_router(career_router)
