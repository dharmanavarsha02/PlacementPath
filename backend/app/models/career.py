from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


DEFAULT_RESUME_SECTION_ORDER: list[str] = [
    "summary",
    "education",
    "skills",
    "projects",
    "experience",
    "certifications",
    "achievements",
]


class ResumeBuilderVersion(Base):
    """Persisted structured ATS-friendly resume version owned by a student."""

    __tablename__ = "resume_builder_versions"
    __table_args__ = (
        CheckConstraint("length(trim(version_name)) > 0", name="ck_resume_builder_name_not_blank"),
        CheckConstraint(
            "template_key IN ('classic_ats', 'modern_clean', 'compact_tech')",
            name="ck_resume_builder_template",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_name: Mapped[str] = mapped_column(String(150), nullable=False)
    template_key: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="classic_ats",
        server_default=text("'classic_ats'"),
    )
    target_role: Mapped[str | None] = mapped_column(String(150), nullable=True)
    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    section_order: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: list(DEFAULT_RESUME_SECTION_ORDER),
        server_default=text(
            "'[\"summary\",\"education\",\"skills\",\"projects\",\"experience\",\"certifications\",\"achievements\"]'::jsonb"
        ),
    )
    content_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    pending_suggestions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class InterviewQuestionAttempt(Base):
    """Individual written interview practice attempt with confidence rating & reattempt tracking."""

    __tablename__ = "interview_question_attempts"
    __table_args__ = (
        CheckConstraint("confidence_level BETWEEN 1 AND 5", name="ck_iq_attempt_confidence"),
        CheckConstraint("attempt_number >= 1", name="ck_iq_attempt_num_pos"),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="ck_iq_attempt_score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(25), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    written_answer: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_level: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    improvement_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    needs_reattempt: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    matched_concepts: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    missed_concepts: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class CompanyPrepPlan(Base):
    """Student-owned company/opportunity preparation plan derived from actual JD & profile."""

    __tablename__ = "company_prep_plans"
    __table_args__ = (
        CheckConstraint("length(trim(company_name)) > 0", name="ck_company_prep_company_not_blank"),
        CheckConstraint("length(trim(role_title)) > 0", name="ck_company_prep_role_not_blank"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    role_title: Mapped[str] = mapped_column(String(200), nullable=False)
    application_id: Mapped[int | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"),
        nullable=True,
    )
    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_opportunities.id", ondelete="SET NULL"),
        nullable=True,
    )
    job_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    plan_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
