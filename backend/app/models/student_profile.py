from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


DEFAULT_ENABLED_TRACKS: list[str] = [
    "dsa",
    "aptitude",
    "development",
    "ai_tech",
    "core_cs",
    "communication",
]

DEFAULT_STUDY_DAYS: list[str] = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint(
            "cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)",
            name="ck_student_profiles_cgpa_range",
        ),
        CheckConstraint(
            "opportunity_preference IN ('Internship', 'Full-Time', 'Both')",
            name="ck_student_profiles_opp_pref",
        ),
        CheckConstraint(
            "daily_study_minutes BETWEEN 15 AND 480",
            name="ck_student_profiles_daily_minutes",
        ),
        CheckConstraint(
            "onboarding_step BETWEEN 1 AND 5",
            name="ck_student_profiles_onboarding_step",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    # Step 1: Academic profile (college name lives on users.college)
    degree: Mapped[str | None] = mapped_column(String(100), nullable=True)
    branch: Mapped[str | None] = mapped_column(String(150), nullable=True)
    current_academic_year: Mapped[str | None] = mapped_column(String(50), nullable=True)
    cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Step 2: Career goals (target_role lives on users.target_role)
    target_placement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    preferred_industries: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    expected_salary_range: Mapped[str | None] = mapped_column(String(80), nullable=True)
    opportunity_preference: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Both",
        server_default=text("'Both'"),
    )

    # Step 3: Current skills self-assessment
    skill_assessment: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Step 5: Study availability & tracks
    daily_study_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=90,
        server_default=text("90"),
    )
    preferred_study_days: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: list(DEFAULT_STUDY_DAYS),
        server_default=text("'[\"Mon\",\"Tue\",\"Wed\",\"Thu\",\"Fri\",\"Sat\"]'::jsonb"),
    )
    enabled_tracks: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: list(DEFAULT_ENABLED_TRACKS),
        server_default=text(
            "'[\"dsa\",\"aptitude\",\"development\",\"ai_tech\",\"core_cs\",\"communication\"]'::jsonb"
        ),
    )
    priority_subjects: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    existing_prep_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Phase 4: per-track starting topic / level preferences so experienced students never start from zero
    track_focus_topics: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Phase 5: study intensity mode (standard | light | exam_period) and AI Mentor preferences
    study_mode: Mapped[str] = mapped_column(
        String(25),
        nullable=False,
        default="standard",
        server_default=text("'standard'"),
    )
    mentor_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Onboarding lifecycle
    onboarding_completed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    onboarding_step: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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

    user: Mapped[User] = relationship(back_populates="student_profile")
