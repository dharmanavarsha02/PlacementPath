import os

from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from authlib.integrations.base_client import OAuthError
from pydantic import BaseModel, Field
from httpx import HTTPError

from app.database import get_db

from app.core.oauth import (
    oauth,
    GOOGLE_REDIRECT_URI,
    GITHUB_REDIRECT_URI
)

from app.core.security import create_access_token
from app.core.oauth_security import generate_session_id

from app.services.oauth_service import (
    create_oauth_login_code,
    consume_oauth_login_code,
)

from app.models.user import User
from app.models.oauth_identity import OAuthIdentity


router = APIRouter(
    prefix="/auth",
    tags=["OAuth Authentication"]
)


FRONTEND_ORIGIN = os.getenv(
    "FRONTEND_ORIGIN",
    "http://localhost:5173"
).rstrip("/")


# ==========================================
# OAUTH EXCHANGE REQUEST SCHEMA
# ==========================================

class OAuthExchangeRequest(BaseModel):

    code: str = Field(
        min_length=43,
        max_length=43,
        pattern=r"^[A-Za-z0-9_-]+$"
    )


# ==========================================
# SHARED OAUTH ACCOUNT HANDLER
# ==========================================

def complete_oauth_login(
    db: Session,
    provider: str,
    provider_user_id: str,
    email: str,
    name: str,
    session_id: str
):

    identity = db.query(OAuthIdentity).filter(
        OAuthIdentity.provider == provider,
        OAuthIdentity.provider_user_id == provider_user_id
    ).first()

    try:

        if identity:

            user = identity.user
            if not user.is_active:
                raise HTTPException(
                    status_code=403,
                    detail="This account has been deactivated."
                )

        else:

            existing_user = db.query(User).filter(
                User.email == email
            ).first()

            if existing_user:

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "An account already exists with this email. "
                        "Please sign in using your existing login method."
                    )
                )

            user = User(
                name=name,
                email=email,
                hashed_password=None,
                role="student",
            )

            db.add(user)
            db.flush()

            new_identity = OAuthIdentity(
                user_id=user.id,
                provider=provider,
                provider_user_id=provider_user_id,
                provider_email=email
            )

            db.add(new_identity)

        login_code = create_oauth_login_code(
            db=db,
            user_id=user.id,
            session_id=session_id
        )

        db.commit()

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Authentication conflict. Please try again."
        )

    return RedirectResponse(
        url=f"{FRONTEND_ORIGIN}/#oauth_code={login_code}",
        status_code=303,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer"
        }
    )


# ==========================================
# GOOGLE LOGIN
# ==========================================

@router.get("/google/login")
async def google_login(request: Request):

    request.session["oauth_session_id"] = (
        generate_session_id()
    )

    return await oauth.google.authorize_redirect(
        request,
        GOOGLE_REDIRECT_URI
    )


# ==========================================
# GOOGLE CALLBACK
# ==========================================

@router.get("/google/callback")
async def google_callback(
    request: Request,
    db: Session = Depends(get_db)
):

    session_id = request.session.get("oauth_session_id")

    if not session_id:

        raise HTTPException(
            status_code=400,
            detail="OAuth session expired. Please sign in again."
        )

    try:

        token = await oauth.google.authorize_access_token(
            request
        )

    except (OAuthError, HTTPError):

        raise HTTPException(
            status_code=400,
            detail="Google authentication failed. Please try again."
        )

    user_info = token.get("userinfo")

    if not user_info:

        raise HTTPException(
            status_code=400,
            detail="Google user information is unavailable"
        )

    google_id = user_info.get("sub")
    email = (user_info.get("email") or "").strip().lower()
    name = (user_info.get("name") or "").strip()
    email_verified = user_info.get("email_verified")

    if (
        not google_id
        or len(google_id) > 255
        or not email
        or len(email) > 320
        or email_verified is not True
    ):

        raise HTTPException(
            status_code=400,
            detail="Google identity could not be verified"
        )

    name = (name or email.split("@")[0] or "Student")[:150]

    return complete_oauth_login(
        db=db,
        provider="google",
        provider_user_id=google_id,
        email=email,
        name=name,
        session_id=session_id
    )


# ==========================================
# GITHUB LOGIN
# ==========================================

@router.get("/github/login")
async def github_login(request: Request):

    request.session["oauth_session_id"] = (
        generate_session_id()
    )

    return await oauth.github.authorize_redirect(
        request,
        GITHUB_REDIRECT_URI
    )


# ==========================================
# GITHUB CALLBACK
# ==========================================

@router.get("/github/callback")
async def github_callback(
    request: Request,
    db: Session = Depends(get_db)
):

    session_id = request.session.get("oauth_session_id")

    if not session_id:

        raise HTTPException(
            status_code=400,
            detail="OAuth session expired. Please sign in again."
        )

    # Exchange GitHub authorization code

    try:

        token = await oauth.github.authorize_access_token(
            request
        )

        # Retrieve GitHub profile

        profile_response = await oauth.github.get(
            "user",
            token=token
        )

        profile_response.raise_for_status()

        profile = profile_response.json()

        # Retrieve verified email addresses

        email_response = await oauth.github.get(
            "user/emails",
            token=token
        )

        email_response.raise_for_status()

        emails = email_response.json()

    except (OAuthError, HTTPError, ValueError):

        raise HTTPException(
            status_code=400,
            detail="GitHub authentication failed. Please try again."
        )

    if not isinstance(profile, dict) or not isinstance(emails, list):

        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub profile information"
        )

    # Extract permanent GitHub user ID

    raw_github_id = profile.get("id")

    if type(raw_github_id) is not int or raw_github_id <= 0:

        raise HTTPException(
            status_code=400,
            detail="GitHub identity could not be verified"
        )

    github_id = str(raw_github_id)

    # Find primary verified email

    email = ""

    for item in emails:

        if (
            isinstance(item, dict)
            and item.get("primary") is True
            and item.get("verified") is True
        ):

            email = (item.get("email") or "").strip().lower()

            if email:
                break

    if not email or len(email) > 320:

        raise HTTPException(
            status_code=400,
            detail="A verified primary GitHub email is required"
        )

    # Extract student name

    name = (
        profile.get("name")
        or profile.get("login")
        or email.split("@")[0]
        or "Student"
    ).strip()[:150]

    name = name or "Student"

    # Create or retrieve PlacementPath account

    return complete_oauth_login(
        db=db,
        provider="github",
        provider_user_id=github_id,
        email=email,
        name=name,
        session_id=session_id
    )


# ==========================================
# OAUTH CODE EXCHANGE
# ==========================================

@router.post("/oauth/exchange")
def exchange_oauth_code(
    data: OAuthExchangeRequest,
    request: Request,
    db: Session = Depends(get_db)
):

    if request.headers.get("origin") != FRONTEND_ORIGIN:

        raise HTTPException(
            status_code=403,
            detail="Invalid request origin"
        )

    session_id = request.session.get("oauth_session_id")

    if not session_id:

        raise HTTPException(
            status_code=401,
            detail="OAuth session expired. Please sign in again."
        )

    user_id = consume_oauth_login_code(
        db=db,
        raw_code=data.code,
        session_id=session_id
    )

    if user_id is None:

        db.rollback()

        raise HTTPException(
            status_code=401,
            detail="Invalid, expired or already used login code."
        )

    access_token = create_access_token(user_id)

    db.commit()

    request.session.pop("oauth_session_id", None)

    return JSONResponse(
        content={
            "access_token": access_token,
            "token_type": "bearer"
        },
        headers={
            "Cache-Control": "no-store",
            "Pragma": "no-cache"
        }
    )