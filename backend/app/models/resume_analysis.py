from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class ResumeAnalysis(Base):
    __tablename__ = "resume_analyses"
    __table_args__ = (
        CheckConstraint("version_number >= 1", name="ck_resume_analyses_version_pos"),
        CheckConstraint("page_count >= 1", name="ck_resume_analyses_pages_pos"),
        CheckConstraint("word_count >= 0", name="ck_resume_analyses_words_non_neg"),
        CheckConstraint(
            "overall_score BETWEEN 0 AND 100",
            name="ck_resume_analyses_overall_range",
        ),
        CheckConstraint(
            "skill_match_score BETWEEN 0 AND 100",
            name="ck_resume_analyses_skill_range",
        ),
        CheckConstraint(
            "keyword_match_score BETWEEN 0 AND 100",
            name="ck_resume_analyses_keyword_range",
        ),
        CheckConstraint(
            "structure_score BETWEEN 0 AND 100",
            name="ck_resume_analyses_structure_range",
        ),
        CheckConstraint(
            "impact_score BETWEEN 0 AND 100",
            name="ck_resume_analyses_impact_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    resume_name: Mapped[str] = mapped_column(String(255), nullable=False)
    resume_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False)
    target_role: Mapped[str] = mapped_column(String(150), nullable=False)
    job_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    job_description_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

    overall_score: Mapped[int] = mapped_column(Integer, nullable=False)
    skill_match_score: Mapped[int] = mapped_column(Integer, nullable=False)
    keyword_match_score: Mapped[int] = mapped_column(Integer, nullable=False)
    structure_score: Mapped[int] = mapped_column(Integer, nullable=False)
    impact_score: Mapped[int] = mapped_column(Integer, nullable=False)

    extracted_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    sections_detected: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    matched_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    missing_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    matched_keywords: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    missing_keywords: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    suggestions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    learning_recommendations: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
    )

    analysis_provider: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="deterministic",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    user: Mapped[User] = relationship(back_populates="resume_analyses")
