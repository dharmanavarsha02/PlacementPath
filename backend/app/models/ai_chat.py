from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class AIChatSession(Base):
    __tablename__ = "ai_chat_sessions"
    __table_args__ = (
        CheckConstraint(
            "length(trim(title)) > 0",
            name="ck_ai_chat_sessions_title_not_blank",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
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
        index=True,
    )

    user: Mapped[User] = relationship(back_populates="ai_chat_sessions")
    messages: Mapped[list[AIChatMessage]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AIChatMessage.created_at.asc(), AIChatMessage.id.asc()",
    )


class AIChatMessage(Base):
    __tablename__ = "ai_chat_messages"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'assistant')",
            name="ck_ai_chat_messages_role",
        ),
        CheckConstraint(
            "length(trim(content)) > 0",
            name="ck_ai_chat_messages_content_not_blank",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("ai_chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    session: Mapped[AIChatSession] = relationship(back_populates="messages")


class DSAGuidanceLog(Base):
    """Records progressive DSA coaching requests separately from verified coding attempts."""

    __tablename__ = "dsa_guidance_logs"
    __table_args__ = (
        CheckConstraint(
            "stage_requested BETWEEN 1 AND 6",
            name="ck_dsa_guidance_logs_stage_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    problem_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    problem_title: Mapped[str] = mapped_column(String(220), nullable=False)
    stage_requested: Mapped[int] = mapped_column(Integer, nullable=False)
    explicit_solution_confirmed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    provider: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="deterministic_fallback",
        server_default=text("'deterministic_fallback'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
