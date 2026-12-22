from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DSACompletion(Base):

    __tablename__ = "dsa_completions"

    problem_id: Mapped[int] = mapped_column(
        ForeignKey(
            "dsa_problems.id",
            ondelete="CASCADE"
        ),
        primary_key=True
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )