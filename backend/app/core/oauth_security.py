import hashlib
import secrets

from datetime import datetime, timedelta, timezone


OAUTH_CODE_EXPIRE_SECONDS = 60


def generate_oauth_code() -> str:
    return secrets.token_urlsafe(32)


def generate_session_id() -> str:
    return secrets.token_urlsafe(32)


def hash_oauth_value(value: str) -> str:
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def get_oauth_code_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(
        seconds=OAUTH_CODE_EXPIRE_SECONDS
    )