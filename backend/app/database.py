import os
from collections.abc import Generator
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


load_dotenv(Path(__file__).resolve().parents[1] / ".env")


class Base(DeclarativeBase):
    pass


DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL and not DATABASE_URL.startswith("postgresql+psycopg://"):
    raise ValueError("DATABASE_URL must use the postgresql+psycopg:// SQLAlchemy driver.")

engine: Engine | None = create_engine(DATABASE_URL, pool_pre_ping=True) if DATABASE_URL else None
SessionLocal = sessionmaker(autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    if engine is None:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set it in backend/.env before using database sessions."
        )

    session = SessionLocal(bind=engine)
    try:
        yield session
    finally:
        session.close()
