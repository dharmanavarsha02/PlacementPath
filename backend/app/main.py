import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware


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


# ==========================================
# DATABASE MIGRATIONS
# ==========================================

# Database schema is managed by Alembic.
# Run "alembic upgrade head" when applying
# reviewed database migrations.


# ==========================================
# FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="PlacementPath API",
    version="1.1.0-dev"
)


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
    https_only=False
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

    return {
        "status": "ok",
        "message": "PlacementPath backend is running"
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