from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UserSettings(Base):

    __tablename__ = "user_settings"

    __table_args__ = (
        CheckConstraint(
            "theme IN ('Light', 'Dark', 'System')",
            name="ck_user_settings_theme",
        ),
        CheckConstraint(
            "daily_dsa_goal BETWEEN 1 AND 100",
            name="ck_user_settings_dsa_goal",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    theme: Mapped[str] = mapped_column(
        String(20),
        default="Light",
        nullable=False,
    )

    daily_dsa_goal: Mapped[int] = mapped_column(
        Integer,
        default=2,
        nullable=False,
    )

    email_notifications: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    study_reminders: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    weekly_summary: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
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