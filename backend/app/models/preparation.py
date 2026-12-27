from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class CodingProblemAttempt(Base):
    """Granular attempt log preserving every attempt on curated or custom coding problems."""

    __tablename__ = "coding_problem_attempts"
    __table_args__ = (
        CheckConstraint(
            "attempt_status IN ('not_started', 'attempted_unable', 'solved_independently', "
            "'solved_with_hints', 'solved_after_solution', 'needs_revision')",
            name="ck_coding_attempts_status",
        ),
        CheckConstraint(
            "assistance_required IN ('none', 'hints', 'editorial', 'solution')",
            name="ck_coding_attempts_assistance",
        ),
        CheckConstraint(
            "attempt_number >= 1",
            name="ck_coding_attempts_number_positive",
        ),
        CheckConstraint(
            "time_spent_minutes BETWEEN 1 AND 360",
            name="ck_coding_attempts_time_range",
        ),
        CheckConstraint(
            "personal_difficulty BETWEEN 1 AND 5",
            name="ck_coding_attempts_personal_diff_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    problem_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    dsa_problem_id: Mapped[int | None] = mapped_column(
        ForeignKey("dsa_problems.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    problem_title: Mapped[str] = mapped_column(String(220), nullable=False)
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="LeetCode")
    platform_problem_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    topic_slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    topic_name: Mapped[str] = mapped_column(String(100), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="Medium")
    problem_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    attempt_status: Mapped[str] = mapped_column(String(40), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    time_spent_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    assistance_required: Mapped[str] = mapped_column(String(20), nullable=False, default="none")
    personal_difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    approach_used: Mapped[str | None] = mapped_column(String(250), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
    next_revision_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )

    user: Mapped[User] = relationship(back_populates="coding_attempts")


class TopicResourceProgress(Base):
    """Tracks student completion and revision schedules for curriculum learning resources."""

    __tablename__ = "topic_resource_progress"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "track_slug",
            "topic_slug",
            "resource_key",
            name="uq_topic_resource_progress_user_resource",
        ),
        CheckConstraint(
            "resource_type IN ('concept', 'exercise', 'interview_q', 'practice_prompt')",
            name="ck_topic_resource_progress_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    track_slug: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    topic_slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_key: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="concept",
        server_default=text("'concept'"),
    )
    completed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_revision_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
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

    user: Mapped[User] = relationship(back_populates="topic_resource_progress")


class DevelopmentMilestone(Base):
    """Student-created software development project milestones & repository links."""

    __tablename__ = "development_milestones"
    __table_args__ = (
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed')",
            name="ck_dev_milestones_status",
        ),
        CheckConstraint(
            "length(trim(milestone_title)) > 0",
            name="ck_dev_milestones_title_not_blank",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    project_name: Mapped[str] = mapped_column(String(150), nullable=False)
    milestone_title: Mapped[str] = mapped_column(String(220), nullable=False)
    repository_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="planned",
        server_default=text("'planned'"),
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="development_milestones")


class CommunicationSession(Base):
    """Manual self-practice log for JAM, Group Discussions, Self-Intro, Behavioural & HR speaking."""

    __tablename__ = "communication_sessions"
    __table_args__ = (
        CheckConstraint(
            "duration_minutes BETWEEN 1 AND 180",
            name="ck_comm_sessions_duration_range",
        ),
        CheckConstraint(
            "confidence_rating BETWEEN 1 AND 5",
            name="ck_comm_sessions_confidence_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    prompt_title: Mapped[str] = mapped_column(String(220), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    confidence_rating: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    improvement_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    practiced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    user: Mapped[User] = relationship(back_populates="communication_sessions")
