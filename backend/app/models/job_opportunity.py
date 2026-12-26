from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class JobOpportunity(Base):
    __tablename__ = "job_opportunities"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="ck_job_opp_title_not_blank"),
        CheckConstraint("length(trim(company_name)) > 0", name="ck_job_opp_company_not_blank"),
        CheckConstraint(
            "opportunity_type IN ('Internship', 'Full-Time', 'Apprenticeship')",
            name="ck_job_opp_type",
        ),
        CheckConstraint(
            "experience_level IN ('Internship', 'Fresher', 'Entry-Level (0-2 yrs)', 'Junior')",
            name="ck_job_opp_exp_level",
        ),
        CheckConstraint(
            "work_mode IN ('Remote', 'Hybrid', 'On-site')",
            name="ck_job_opp_work_mode",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    dedup_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    country: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        default="India",
        server_default=text("'India'"),
    )
    opportunity_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Full-Time",
        server_default=text("'Full-Time'"),
    )
    experience_level: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="Fresher",
        server_default=text("'Fresher'"),
    )
    work_mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Remote",
        server_default=text("'Remote'"),
    )
    compensation_text: Mapped[str | None] = mapped_column(String(150), nullable=True)
    required_skills: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    apply_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    application_deadline: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        index=True,
    )
    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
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
        index=True,
    )


class SavedOpportunity(Base):
    __tablename__ = "saved_opportunities"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "opportunity_id",
            name="uq_saved_user_opportunity",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("job_opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    linked_application_id: Mapped[int | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="saved_opportunities")
    opportunity: Mapped[JobOpportunity] = relationship()
