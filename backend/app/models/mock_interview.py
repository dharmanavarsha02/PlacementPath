from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .user import User


class MockInterviewSession(Base):
    __tablename__ = "mock_interview_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'completed')",
            name="ck_mock_interview_sessions_status",
        ),
        CheckConstraint(
            "total_questions BETWEEN 1 AND 15",
            name="ck_mock_interview_sessions_total_q",
        ),
        CheckConstraint(
            "answered_questions >= 0",
            name="ck_mock_interview_sessions_answered_non_neg",
        ),
        CheckConstraint(
            "average_score IS NULL OR average_score BETWEEN 0 AND 100",
            name="ck_mock_interview_sessions_avg_score",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_role: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="in_progress",
        server_default=text("'in_progress'"),
    )
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    answered_questions: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    average_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    overall_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    improvement_areas: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    evaluation_provider: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="deterministic_fallback",
        server_default=text("'deterministic_fallback'"),
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    user: Mapped[User] = relationship(back_populates="mock_interview_sessions")
    answers: Mapped[list[MockInterviewAnswer]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="MockInterviewAnswer.question_order.asc()",
    )


class MockInterviewAnswer(Base):
    __tablename__ = "mock_interview_answers"
    __table_args__ = (
        CheckConstraint(
            "question_order >= 1",
            name="ck_mock_interview_answers_order_pos",
        ),
        CheckConstraint(
            "score IS NULL OR score BETWEEN 0 AND 100",
            name="ck_mock_interview_answers_score_range",
        ),
        CheckConstraint(
            "concept_coverage_score IS NULL OR concept_coverage_score BETWEEN 0 AND 100",
            name="ck_mock_interview_answers_concept_range",
        ),
        CheckConstraint(
            "clarity_structure_score IS NULL OR clarity_structure_score BETWEEN 0 AND 100",
            name="ck_mock_interview_answers_clarity_range",
        ),
        CheckConstraint(
            "depth_examples_score IS NULL OR depth_examples_score BETWEEN 0 AND 100",
            name="ck_mock_interview_answers_depth_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("mock_interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_order: Mapped[int] = mapped_column(Integer, nullable=False)
    question_key: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    expected_concepts: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    reference_answer: Mapped[str] = mapped_column(Text, nullable=False)

    user_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    concept_coverage_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    clarity_structure_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    depth_examples_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    matched_concepts: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    missed_concepts: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    improvement_tips: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    evaluation_provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    session: Mapped[MockInterviewSession] = relationship(back_populates="answers")
