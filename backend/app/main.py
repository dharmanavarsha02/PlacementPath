import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.auth import router as auth_router
from app.routers.dsa import router as dsa_router
from app.routers.skill import router as skill_router
from app.routers.roadmap import router as roadmap_router


# Load environment variables
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


# Initialize FastAPI
app = FastAPI(
    title="PlacementPath API"
)


# Frontend origins
frontend_origins = [
    os.getenv(
        "FRONTEND_ORIGIN",
        "http://localhost:5173"
    ),
    "http://127.0.0.1:5173",
]


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Backend health check
@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "message": "PlacementPath API is running"
    }


# Register API routers
app.include_router(auth_router)

app.include_router(dsa_router)

app.include_router(skill_router)

app.include_router(roadmap_router)