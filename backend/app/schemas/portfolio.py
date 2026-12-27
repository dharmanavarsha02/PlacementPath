from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


def _validate_optional_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must use http:// or https:// with a valid domain.")
    return cleaned


ProjectStatus = Literal["Planned", "In Progress", "Completed", "Deployed"]


class PortfolioUpdate(BaseModel):
    github: HttpUrl | None = None
    linkedin: HttpUrl | None = None
    portfolio_url: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=150)
    headline: str | None = Field(default=None, max_length=200)
    achievements: list[dict[str, Any]] | None = None
    external_ai_resume_consent: bool | None = None

    @field_validator("portfolio_url")
    @classmethod
    def check_portfolio_url(cls, v: str | None) -> str | None:
        return _validate_optional_http_url(v)


class PortfolioResponse(BaseModel):
    id: int
    user_id: int
    github: str | None = None
    linkedin: str | None = None
    portfolio_url: str | None = None
    phone: str | None = None
    location: str | None = None
    headline: str | None = None
    achievements: list[dict[str, Any]] = Field(default_factory=list)
    external_ai_resume_consent: bool = False
    resume_name: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    detail: str = Field(min_length=1, max_length=5000)
    tech_stack: list[str] = Field(default_factory=list, max_length=30)
    github_url: str | None = Field(default=None, max_length=500)
    live_url: str | None = Field(default=None, max_length=500)
    status: ProjectStatus = "In Progress"
    contributions: str | None = Field(default=None, max_length=3000)
    features: list[str] = Field(default_factory=list, max_length=25)
    challenges: str | None = Field(default=None, max_length=3000)
    architecture_overview: str | None = Field(default=None, max_length=3000)
    verified_metrics: str | None = Field(default=None, max_length=1500)
    included_in_resume: bool = False
    source_milestone_id: int | None = None

    @field_validator("github_url", "live_url")
    @classmethod
    def check_project_urls(cls, v: str | None) -> str | None:
        return _validate_optional_http_url(v)


class ProjectUpdate(ProjectCreate):
    pass


class ProjectResponse(ProjectCreate):
    id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CertificationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    issuer: str = Field(min_length=1, max_length=200)


class CertificationUpdate(CertificationCreate):
    pass


class CertificationResponse(CertificationCreate):
    id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResumeResponse(BaseModel):
    message: str
    resume_name: str


class CompletePortfolioResponse(BaseModel):
    profile: PortfolioResponse
    projects: list[ProjectResponse]
    certifications: list[CertificationResponse]
