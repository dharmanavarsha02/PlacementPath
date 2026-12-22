from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ==========================================
# USER PROFILE
# ==========================================

class ProfileUpdate(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    college: str | None = Field(
        default=None,
        max_length=255,
    )

    graduation_year: int | None = Field(
        default=None,
        ge=1900,
        le=2100,
    )

    target_role: str | None = Field(
        default=None,
        max_length=150,
    )


class ProfileResponse(BaseModel):

    id: int
    name: str
    email: str
    college: str | None = None
    graduation_year: int | None = None
    target_role: str | None = None
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


# ==========================================
# USER PREFERENCES
# ==========================================

class PreferencesUpdate(BaseModel):

    theme: Literal["Light", "Dark", "System"] = "Light"

    daily_dsa_goal: int = Field(
        default=2,
        ge=1,
        le=100,
    )

    email_notifications: bool = False

    study_reminders: bool = True

    weekly_summary: bool = False


class PreferencesResponse(PreferencesUpdate):

    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


# ==========================================
# CHANGE PASSWORD
# ==========================================

class PasswordChange(BaseModel):

    current_password: str = Field(
        min_length=1,
        max_length=128,
    )

    new_password: str = Field(
        min_length=8,
        max_length=128,
    )

    confirm_password: str = Field(
        min_length=8,
        max_length=128,
    )


class PasswordChangeResponse(BaseModel):

    message: str


# ==========================================
# COMPLETE SETTINGS RESPONSE
# ==========================================

class CompleteSettingsResponse(BaseModel):

    profile: ProfileResponse

    preferences: PreferencesResponse