from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Skill(Base):
    __tablename__ = "skills"
    __table_args__ = (
        UniqueConstraint("user_id", "skill_name", name="uq_skills_user_skill_name"),
        CheckConstraint(
            "proficiency BETWEEN 0 AND 100",
            name="ck_skills_proficiency_range",
        ),
        CheckConstraint(
            "status IN ('Learning', 'Completed')",
            name="ck_skills_status",
        ),
        CheckConstraint("length(trim(skill_name)) > 0", name="ck_skills_name_not_blank"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    skill_name: Mapped[str] = mapped_column(String(150), nullable=False)
    proficiency: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Learning",
        server_default="Learning",
    )

    user: Mapped[User] = relationship(back_populates="skills")
