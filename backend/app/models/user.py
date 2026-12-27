from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .application import Application
    from .dsa_problem import DSAProblem
    from .roadmap_task import RoadmapTask
    from .skill import Skill
    from .oauth_identity import OAuthIdentity
    from .coding_profile import CodingProfile
    from .dsa_target import DSATarget
    from .ai_chat import AIChatSession
    from .resume_analysis import ResumeAnalysis
    from .mock_interview import MockInterviewSession
    from .job_opportunity import SavedOpportunity
    from .readiness_snapshot import ReadinessSnapshot
    from .student_profile import StudentProfile
    from .preparation import (
        CodingProblemAttempt,
        CommunicationSession,
        DevelopmentMilestone,
        TopicResourceProgress,
    )


class User(Base):

    __tablename__ = "users"

    __table_args__ = (
        UniqueConstraint(
            "email",
            name="uq_users_email",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_users_name_not_blank",
        ),
        CheckConstraint(
            "length(trim(email)) > 0",
            name="ck_users_email_not_blank",
        ),
        CheckConstraint(
            "graduation_year IS NULL OR graduation_year BETWEEN 1900 AND 2100",
            name="ck_users_graduation_year_range",
        ),
    )

    # ==========================================
    # USER INFORMATION
    # ==========================================

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(320),
        nullable=False,
    )

    hashed_password: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    college: Mapped[str | None] = mapped_column(
        String(255),
    )

    graduation_year: Mapped[int | None] = mapped_column(
        Integer,
    )

    target_role: Mapped[str | None] = mapped_column(
        String(150),
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # ==========================================
    # EXISTING RELATIONSHIPS
    # ==========================================

    dsa_problems: Mapped[list[DSAProblem]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    skills: Mapped[list[Skill]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    applications: Mapped[list[Application]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    roadmap_tasks: Mapped[list[RoadmapTask]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # ==========================================
    # OAUTH RELATIONSHIPS
    # ==========================================

    oauth_identities: Mapped[list[OAuthIdentity]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    coding_profiles: Mapped[list[CodingProfile]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    dsa_target: Mapped[DSATarget | None] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    ai_chat_sessions: Mapped[list[AIChatSession]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    resume_analyses: Mapped[list[ResumeAnalysis]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    mock_interview_sessions: Mapped[list[MockInterviewSession]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    saved_opportunities: Mapped[list[SavedOpportunity]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    readiness_snapshots: Mapped[list[ReadinessSnapshot]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    student_profile: Mapped[StudentProfile | None] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    coding_attempts: Mapped[list[CodingProblemAttempt]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    topic_resource_progress: Mapped[list[TopicResourceProgress]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    development_milestones: Mapped[list[DevelopmentMilestone]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    communication_sessions: Mapped[list[CommunicationSession]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )