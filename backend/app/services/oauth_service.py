from datetime import datetime, timezone

from sqlalchemy import update, func
from sqlalchemy.orm import Session

from app.models.oauth_login_code import OAuthLoginCode

from app.core.oauth_security import (
    generate_oauth_code,
    hash_oauth_value,
    get_oauth_code_expiry,
)


# ==========================================
# CREATE TEMPORARY LOGIN CODE
# ==========================================

def create_oauth_login_code(
    db: Session,
    user_id: int,
    session_id: str,
) -> str:

    if not session_id:
        raise ValueError("OAuth session is missing")

    raw_code = generate_oauth_code()

    login_code = OAuthLoginCode(
        user_id=user_id,
        code_hash=hash_oauth_value(raw_code),
        session_hash=hash_oauth_value(session_id),
        expires_at=get_oauth_code_expiry(),
    )

    db.add(login_code)
    db.flush()

    return raw_code


# ==========================================
# CONSUME TEMPORARY LOGIN CODE
# ==========================================

def consume_oauth_login_code(
    db: Session,
    raw_code: str,
    session_id: str,
) -> int | None:

    if not raw_code or not session_id:
        return None

    statement = (
        update(OAuthLoginCode)
        .where(
            OAuthLoginCode.code_hash
            == hash_oauth_value(raw_code),

            OAuthLoginCode.session_hash
            == hash_oauth_value(session_id),

            OAuthLoginCode.used_at.is_(None),

            OAuthLoginCode.expires_at > func.now(),
        )
        .values(
            used_at=datetime.now(timezone.utc)
        )
        .returning(OAuthLoginCode.user_id)
    )

    result = db.execute(statement)

    return result.scalar_one_or_none()