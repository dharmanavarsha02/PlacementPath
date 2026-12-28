from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class DSATarget(Base):
    __tablename__ = "dsa_targets"
    __table_args__ = (
        CheckConstraint(
            "daily_target BETWEEN 1 AND 50",
            name="ck_dsa_targets_daily_range",
        ),
        CheckConstraint(
            "weekly_target BETWEEN 1 AND 200",
            name="ck_dsa_targets_weekly_range",
        ),
        CheckConstraint(
            "monthly_target BETWEEN 1 AND 1000",
            name="ck_dsa_targets_monthly_range",
        ),
        CheckConstraint(
            "total_target BETWEEN 1 AND 5000",
            name="ck_dsa_targets_total_range",
        ),
        CheckConstraint(
            "target_easy_pct BETWEEN 0 AND 100",
            name="ck_dsa_targets_easy_pct",
        ),
        CheckConstraint(
            "target_medium_pct BETWEEN 0 AND 100",
            name="ck_dsa_targets_medium_pct",
        ),
        CheckConstraint(
            "target_hard_pct BETWEEN 0 AND 100",
            name="ck_dsa_targets_hard_pct",
        ),
        CheckConstraint(
            "target_easy_pct + target_medium_pct + target_hard_pct = 100",
            name="ck_dsa_targets_pct_sum_100",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    daily_target: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
        server_default=text("2"),
    )
    weekly_target: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=10,
        server_default=text("10"),
    )
    monthly_target: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=40,
        server_default=text("40"),
    )
    total_target: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=150,
        server_default=text("150"),
    )
    target_easy_pct: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=30,
        server_default=text("30"),
    )
    target_medium_pct: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=50,
        server_default=text("50"),
    )
    target_hard_pct: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
        server_default=text("20"),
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

    user: Mapped[User] = relationship(back_populates="dsa_target")
