from app.routers.auth import router as auth_router
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(title="PlacementPath API")

frontend_origins = [os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")]
if "http://127.0.0.1:5173" not in frontend_origins:
    frontend_origins.append("http://127.0.0.1:5173")

app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "message": "PlacementPath API is running",
    }
app.include_router(auth_router)