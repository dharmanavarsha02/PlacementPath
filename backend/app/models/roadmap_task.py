from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Integer, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RoadmapTask(Base):
    __tablename__ = "roadmap_tasks"
    __table_args__ = (
        CheckConstraint("week_number >= 1", name="ck_roadmap_tasks_week_number_positive"),
        CheckConstraint("length(trim(title)) > 0", name="ck_roadmap_tasks_title_not_blank"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    week_number: Mapped[int] = mapped_column(Integer, nullable=False)
    completed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )
    due_date: Mapped[date | None] = mapped_column(Date)

    user: Mapped[User] = relationship(back_populates="roadmap_tasks")
