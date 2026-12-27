from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(
            "status IN ("
            "'Saved', 'Applied', "
            "'Assessment', 'Assessment scheduled', 'Assessment completed', "
            "'Interview', 'Interview scheduled', 'Interview completed', "
            "'Selected', 'Offer received', 'Rejected', 'Withdrawn'"
            ")",
            name="ck_applications_status",
        ),
        CheckConstraint(
            "length(trim(company_name)) > 0",
            name="ck_applications_company_not_blank",
        ),
        CheckConstraint(
            "length(trim(job_role)) > 0",
            name="ck_applications_role_not_blank",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    job_role: Mapped[str] = mapped_column(String(200), nullable=False)
    application_date: Mapped[date] = mapped_column(Date, nullable=False)
    deadline: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="Applied",
        server_default="Applied",
    )
    job_link: Mapped[str | None] = mapped_column(String(2048))
    notes: Mapped[str | None] = mapped_column(Text)

    # Phase 6 consolidated application metadata
    job_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    resume_version_used: Mapped[str | None] = mapped_column(String(150), nullable=True)
    interview_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status_history: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    user: Mapped[User] = relationship(back_populates="applications")
