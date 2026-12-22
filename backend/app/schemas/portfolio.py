from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


# ==========================================
# PORTFOLIO PROFILE SCHEMAS
# ==========================================

class PortfolioUpdate(BaseModel):

    github: HttpUrl | None = None

    linkedin: HttpUrl | None = None


class PortfolioResponse(BaseModel):

    id: int

    user_id: int

    github: str | None = None

    linkedin: str | None = None

    resume_name: str | None = None

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# PROJECT SCHEMAS
# ==========================================

class ProjectCreate(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=200
    )

    detail: str = Field(
        min_length=1,
        max_length=5000
    )


class ProjectUpdate(ProjectCreate):

    pass


class ProjectResponse(ProjectCreate):

    id: int

    user_id: int

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# CERTIFICATION SCHEMAS
# ==========================================

class CertificationCreate(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=200
    )

    issuer: str = Field(
        min_length=1,
        max_length=200
    )


class CertificationUpdate(CertificationCreate):

    pass


class CertificationResponse(CertificationCreate):

    id: int

    user_id: int

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# RESUME RESPONSE SCHEMA
# ==========================================

class ResumeResponse(BaseModel):

    message: str

    resume_name: str


# ==========================================
# COMPLETE PORTFOLIO RESPONSE
# ==========================================

class CompletePortfolioResponse(BaseModel):

    profile: PortfolioResponse

    projects: list[ProjectResponse]

    certifications: list[CertificationResponse]