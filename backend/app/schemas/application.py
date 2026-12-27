from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


ApplicationStatus = Literal[
    "Saved",
    "Applied",
    "Assessment",
    "Assessment scheduled",
    "Assessment completed",
    "Interview",
    "Interview scheduled",
    "Interview completed",
    "Selected",
    "Offer received",
    "Rejected",
    "Withdrawn",
]


def _validate_safe_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must start with http:// or https:// and include a valid host.")
    return cleaned


class ApplicationBase(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    job_role: str = Field(min_length=1, max_length=200)
    application_date: date
    deadline: date | None = None
    status: ApplicationStatus = "Applied"
    job_link: str | None = Field(default=None, max_length=2048)
    notes: str | None = Field(default=None, max_length=4000)
    job_description: str | None = Field(default=None, max_length=15000)
    resume_version_used: str | None = Field(default=None, max_length=150)
    interview_date: datetime | None = None
    follow_up_date: date | None = None

    @field_validator("job_link")
    @classmethod
    def check_job_link(cls, v: str | None) -> str | None:
        return _validate_safe_url(v)


class ApplicationCreate(ApplicationBase):
    allow_duplicate: bool = False


class ApplicationUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    job_role: str | None = Field(default=None, min_length=1, max_length=200)
    application_date: date | None = None
    deadline: date | None = None
    status: ApplicationStatus | None = None
    job_link: str | None = Field(default=None, max_length=2048)
    notes: str | None = Field(default=None, max_length=4000)
    job_description: str | None = Field(default=None, max_length=15000)
    resume_version_used: str | None = Field(default=None, max_length=150)
    interview_date: datetime | None = None
    follow_up_date: date | None = None
    status_note: str | None = Field(default=None, max_length=300)

    @field_validator("job_link")
    @classmethod
    def check_job_link(cls, v: str | None) -> str | None:
        return _validate_safe_url(v)


class ApplicationResponse(ApplicationBase):
    id: int
    user_id: int
    status_history: list[dict[str, Any]] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
