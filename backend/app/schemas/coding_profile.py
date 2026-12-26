from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


PlatformType = Literal["leetcode", "geeksforgeeks", "hackerrank"]

USERNAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"


def normalize_username(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("@"):
        cleaned = cleaned[1:].strip()
    return cleaned


class CodingProfileCreate(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    platform: PlatformType

    username: str = Field(
        min_length=1,
        max_length=100,
        pattern=USERNAME_PATTERN,
        description="Public platform handle (letters, numbers, '.', '_', '-').",
    )

    target_solved: int | None = Field(
        default=None,
        ge=1,
        le=10000,
        description="Optional student-defined solved problems goal.",
    )

    total_solved: int | None = Field(default=None, ge=0, le=50000)
    easy_solved: int | None = Field(default=None, ge=0, le=50000)
    medium_solved: int | None = Field(default=None, ge=0, le=50000)
    hard_solved: int | None = Field(default=None, ge=0, le=50000)

    @field_validator("username", mode="before")
    @classmethod
    def clean_username(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_username(value)
        return value

    @model_validator(mode="after")
    def validate_manual_stats(self) -> "CodingProfileCreate":
        manual_fields = (
            self.total_solved,
            self.easy_solved,
            self.medium_solved,
            self.hard_solved,
        )
        has_manual_stats = any(v is not None for v in manual_fields)

        if self.platform == "leetcode" and has_manual_stats:
            raise ValueError(
                "LeetCode statistics are synchronized from your public profile and cannot be entered manually."
            )

        if has_manual_stats:
            breakdown = [self.easy_solved, self.medium_solved, self.hard_solved]
            breakdown_sum = sum(v or 0 for v in breakdown)
            if self.total_solved is not None and self.total_solved < breakdown_sum:
                raise ValueError(
                    "Total solved cannot be less than Easy + Medium + Hard solved."
                )

        return self


class CodingProfileUpdate(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    username: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        pattern=USERNAME_PATTERN,
    )

    target_solved: int | None = Field(default=None, ge=1, le=10000)
    total_solved: int | None = Field(default=None, ge=0, le=50000)
    easy_solved: int | None = Field(default=None, ge=0, le=50000)
    medium_solved: int | None = Field(default=None, ge=0, le=50000)
    hard_solved: int | None = Field(default=None, ge=0, le=50000)

    @field_validator("username", mode="before")
    @classmethod
    def clean_username(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_username(value)
        return value


class CodingProfileResponse(BaseModel):

    id: int
    platform: str
    platform_name: str
    username: str
    profile_url: str

    total_solved: int | None
    easy_solved: int | None
    medium_solved: int | None
    hard_solved: int | None
    target_solved: int | None
    goal_progress_percent: int | None

    sync_mode: str
    supports_auto_sync: bool
    is_verified: bool
    verification_label: str
    integration_note: str

    last_synced: datetime | None
    last_sync_status: str | None
    last_sync_error: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlatformCapabilityResponse(BaseModel):

    id: str
    display_name: str
    sync_mode: str
    supports_auto_sync: bool
    username_hint: str
    integration_note: str


class CodingProfilesSummaryResponse(BaseModel):

    profiles: list[CodingProfileResponse]
    platforms: list[PlatformCapabilityResponse]
    connected_count: int
    auto_synced_count: int
    manual_count: int
    combined_total_solved: int
    combined_easy_solved: int
    combined_medium_solved: int
    combined_hard_solved: int
    combined_target_solved: int
    overall_goal_progress_percent: int | None
