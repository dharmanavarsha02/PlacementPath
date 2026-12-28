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
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class CodingProfile(Base):

    __tablename__ = "coding_profiles"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "platform",
            name="uq_user_coding_platform",
        ),
        CheckConstraint(
            "platform IN ('leetcode', 'geeksforgeeks', 'hackerrank')",
            name="ck_coding_profiles_platform",
        ),
        CheckConstraint(
            "length(trim(username)) > 0",
            name="ck_coding_profiles_username_not_blank",
        ),
        CheckConstraint(
            "sync_mode IN ('auto_public', 'manual')",
            name="ck_coding_profiles_sync_mode",
        ),
        CheckConstraint(
            "last_sync_status IS NULL OR last_sync_status IN ('synced', 'manual', 'failed', 'pending')",
            name="ck_coding_profiles_last_sync_status",
        ),
        CheckConstraint(
            "total_solved IS NULL OR total_solved >= 0",
            name="ck_coding_profiles_total_non_negative",
        ),
        CheckConstraint(
            "easy_solved IS NULL OR easy_solved >= 0",
            name="ck_coding_profiles_easy_non_negative",
        ),
        CheckConstraint(
            "medium_solved IS NULL OR medium_solved >= 0",
            name="ck_coding_profiles_medium_non_negative",
        ),
        CheckConstraint(
            "hard_solved IS NULL OR hard_solved >= 0",
            name="ck_coding_profiles_hard_non_negative",
        ),
        CheckConstraint(
            "target_solved IS NULL OR target_solved BETWEEN 1 AND 10000",
            name="ck_coding_profiles_target_solved_range",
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

    platform: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    username: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    total_solved: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    easy_solved: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    medium_solved: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    hard_solved: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    target_solved: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    sync_mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="auto_public",
        server_default=text("'auto_public'"),
    )

    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    last_synced: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_sync_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    last_sync_error: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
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

    user: Mapped[User] = relationship(
        back_populates="coding_profiles",
    )
