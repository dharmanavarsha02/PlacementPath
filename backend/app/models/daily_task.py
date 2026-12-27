from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DailyTask(Base):
    __tablename__ = "daily_tasks"
    __table_args__ = (
        CheckConstraint(
            "estimated_minutes BETWEEN 5 AND 240",
            name="ck_daily_tasks_est_minutes",
        ),
        CheckConstraint(
            "status IN ('pending', 'completed', 'skipped', 'rescheduled')",
            name="ck_daily_tasks_status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    due_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )

    completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # PlacementPath 2.0 actionable task metadata
    category: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        default="Personal",
        server_default=text("'Personal'"),
    )

    track_slug: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    topic: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    difficulty: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    estimated_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=30,
        server_default=text("30"),
    )

    platform: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        default="Personal Task",
        server_default=text("'Personal Task'"),
    )

    resource_url: Mapped[str | None] = mapped_column(
        String(2048),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )

    source_problem_id: Mapped[int | None] = mapped_column(
        ForeignKey("dsa_problems.id", ondelete="SET NULL"),
        nullable=True,
    )

    source_catalog_key: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    ai_generated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
