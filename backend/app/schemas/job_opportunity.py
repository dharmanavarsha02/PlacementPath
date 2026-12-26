from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


OpportunityType = Literal["Internship", "Full-Time", "Apprenticeship"]
ExperienceLevel = Literal["Internship", "Fresher", "Entry-Level (0-2 yrs)", "Junior"]
WorkMode = Literal["Remote", "Hybrid", "On-site"]


class JobImportRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=2, max_length=250)
    company_name: str = Field(min_length=1, max_length=200)
    location: str = Field(default="Bengaluru, India", min_length=2, max_length=200)
    country: str = Field(default="India", min_length=2, max_length=80)
    opportunity_type: OpportunityType = "Internship"
    experience_level: ExperienceLevel = "Internship"
    work_mode: WorkMode = "Hybrid"
    compensation_text: str | None = Field(default=None, max_length=150)
    required_skills: list[str] = Field(default_factory=list, max_length=25)
    description: str | None = Field(default=None, max_length=10000)
    apply_url: HttpUrl
    application_deadline: date | None = None
    source_name: str = Field(default="Manual Official Import", min_length=2, max_length=100)

    @field_validator("required_skills", mode="before")
    @classmethod
    def clean_skills(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return [s.strip() for s in value.split(",") if s.strip()]
        if isinstance(value, list):
            return [str(s).strip() for s in value if str(s).strip()]
        return []


class JobProviderInfo(BaseModel):
    id: str
    name: str
    configured: bool
    requires_credentials: bool
    attribution_url: str
    status_note: str


class JobCompatibilityBreakdown(BaseModel):
    skill_score: int
    role_score: int
    eligibility_score: int
    explanation: str


class JobOpportunityResponse(BaseModel):
    id: int
    is_manual_import: bool
    title: str
    company_name: str
    location: str
    country: str
    opportunity_type: str
    experience_level: str
    work_mode: str
    compensation_text: str | None = None
    required_skills: list[str]
    description: str | None = None
    apply_url: str
    application_deadline: date | None = None
    is_expired: bool
    days_until_deadline: int | None = None
    source_name: str
    source_url: str | None = None
    posted_at: datetime | None = None
    last_synced_at: datetime

    compatibility_score: int
    compatibility_breakdown: JobCompatibilityBreakdown
    matched_skills: list[str]
    missing_skills: list[str]
    is_saved: bool
    tracked_application_id: int | None = None


class JobDiscoveryResponse(BaseModel):
    target_role: str
    student_skills_count: int
    resume_skills_used: bool
    total_matching: int
    saved_count: int
    expired_hidden_count: int
    last_feed_sync_at: datetime | None = None
    providers: list[JobProviderInfo]
    opportunities: list[JobOpportunityResponse]
    scoring_note: str


class JobSyncResponse(BaseModel):
    providers_attempted: list[str]
    providers_succeeded: list[str]
    provider_errors: list[str]
    fetched_count: int
    added_count: int
    duplicates_skipped: int
    synced_at: datetime
    message: str


class TrackApplicationResponse(BaseModel):
    application_id: int
    already_tracked: bool
    message: str
