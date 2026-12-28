from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.dependencies import get_current_user

from app.core.security import (
    hash_password,
    verify_password,
)

from app.models.user import User
from app.models.oauth_identity import OAuthIdentity
from app.models.user_settings import UserSettings

from app.schemas.settings import (
    ProfileUpdate,
    ProfileResponse,
    PreferencesUpdate,
    PreferencesResponse,
    CompleteSettingsResponse,
    PasswordChange,
    PasswordChangeResponse,
)


router = APIRouter(
    prefix="/settings",
    tags=["Settings & User Profile"],
)


# ==========================================
# GET OR CREATE USER SETTINGS
# ==========================================

def get_or_create_settings(
    db: Session,
    user_id: int,
):

    settings = db.scalar(
        select(UserSettings).where(
            UserSettings.user_id == user_id
        )
    )

    if settings is not None:
        return settings

    settings = UserSettings(
        user_id=user_id
    )

    db.add(settings)

    try:

        db.commit()
        db.refresh(settings)

    except IntegrityError:

        db.rollback()

        settings = db.scalar(
            select(UserSettings).where(
                UserSettings.user_id == user_id
            )
        )

        if settings is None:

            raise HTTPException(
                status_code=500,
                detail="Unable to create user settings.",
            )

    return settings


# ==========================================
# GET COMPLETE SETTINGS
# ==========================================

@router.get(
    "",
    response_model=CompleteSettingsResponse,
)
def get_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    settings = get_or_create_settings(
        db,
        current_user.id,
    )

    return {
        "profile": current_user,
        "preferences": settings,
    }


# ==========================================
# GET USER PROFILE
# ==========================================

@router.get(
    "/profile",
    response_model=ProfileResponse,
)
def get_profile(
    current_user: User = Depends(get_current_user),
):

    return current_user


# ==========================================
# UPDATE USER PROFILE
# ==========================================

@router.put(
    "/profile",
    response_model=ProfileResponse,
)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    name = payload.name.strip()

    if not name:

        raise HTTPException(
            status_code=422,
            detail="Name cannot be empty.",
        )

    current_user.name = name

    current_user.college = (
        payload.college.strip() or None
        if payload.college
        else None
    )

    current_user.graduation_year = (
        payload.graduation_year
    )

    current_user.target_role = (
        payload.target_role.strip() or None
        if payload.target_role
        else None
    )

    db.commit()
    db.refresh(current_user)

    return current_user


# ==========================================
# GET USER PREFERENCES
# ==========================================

@router.get(
    "/preferences",
    response_model=PreferencesResponse,
)
def get_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return get_or_create_settings(
        db,
        current_user.id,
    )


# ==========================================
# UPDATE USER PREFERENCES
# ==========================================

@router.put(
    "/preferences",
    response_model=PreferencesResponse,
)
def update_preferences(
    payload: PreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    settings = get_or_create_settings(
        db,
        current_user.id,
    )

    settings.theme = payload.theme

    settings.daily_dsa_goal = (
        payload.daily_dsa_goal
    )

    settings.email_notifications = (
        payload.email_notifications
    )

    settings.study_reminders = (
        payload.study_reminders
    )

    settings.weekly_summary = (
        payload.weekly_summary
    )

    db.commit()
    db.refresh(settings)

    return settings


# ==========================================
# CHANGE USER PASSWORD
# ==========================================

@router.put(
    "/password",
    response_model=PasswordChangeResponse,
)
def change_password(
    payload: PasswordChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    # Prevent password changes for passwordless accounts

    if not current_user.hashed_password:

        raise HTTPException(
            status_code=400,
            detail=(
                "This account does not have a local password. "
                "Please sign in using your connected provider."
            ),
        )

    # Verify current password

    if not verify_password(
        payload.current_password,
        current_user.hashed_password,
    ):

        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect.",
        )

    # Check password confirmation

    if payload.new_password != payload.confirm_password:

        raise HTTPException(
            status_code=400,
            detail="New passwords do not match.",
        )

    # Prevent reuse of current password

    if verify_password(
        payload.new_password,
        current_user.hashed_password,
    ):

        raise HTTPException(
            status_code=400,
            detail="New password must be different from current password.",
        )

    # Hash new password

    current_user.hashed_password = hash_password(
        payload.new_password
    )

    # Save new password

    db.commit()

    return {
        "message": "Password changed successfully."
    }

# ==========================================
# GET CONNECTED ACCOUNTS
# ==========================================

@router.get("/connected-accounts")
def get_connected_accounts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    identities = db.scalars(
        select(OAuthIdentity).where(
            OAuthIdentity.user_id == current_user.id
        )
    ).all()

    providers = {
        identity.provider: identity
        for identity in identities
    }

    return {
        "email": {
            "connected": bool(current_user.hashed_password),
            "email": current_user.email,
        },
        "google": {
            "connected": "google" in providers,
            "email": (
                providers["google"].provider_email
                if "google" in providers
                else None
            ),
        },
        "github": {
            "connected": "github" in providers,
            "email": (
                providers["github"].provider_email
                if "github" in providers
                else None
            ),
        },
    }