from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func,
)

from app.database import Base


class OAuthLinkIntent(Base):

    __tablename__ = "oauth_link_intents"

    __table_args__ = (
        CheckConstraint(
            "provider IN ('google', 'github')",
            name="ck_oauth_link_provider",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    provider = Column(
        String(50),
        nullable=False,
    )

    intent_hash = Column(
        String(64),
        nullable=False,
        unique=True,
    )

    session_hash = Column(
        String(64),
        nullable=False,
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    used_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )