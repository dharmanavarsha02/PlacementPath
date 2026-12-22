from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


ApplicationStatus = Literal[
    "Applied",
    "Assessment",
    "Interview",
    "Selected",
    "Rejected"
]


class ApplicationBase(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    job_role: str = Field(min_length=1, max_length=200)
    application_date: date
    deadline: date | None = None
    status: ApplicationStatus = "Applied"
    job_link: str | None = Field(default=None, max_length=2048)
    notes: str | None = None


class ApplicationCreate(ApplicationBase):
    pass


class ApplicationUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    job_role: str | None = Field(default=None, min_length=1, max_length=200)
    application_date: date | None = None
    deadline: date | None = None
    status: ApplicationStatus | None = None
    job_link: str | None = Field(default=None, max_length=2048)
    notes: str | None = None


class ApplicationResponse(ApplicationBase):
    id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)