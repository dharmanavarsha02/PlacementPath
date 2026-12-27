from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


ResumeTemplateKey = Literal["classic_ats", "modern_clean", "compact_tech"]


def _validate_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must begin with http:// or https:// and include a valid domain.")
    return cleaned


# ==========================================
# CAREER OVERVIEW & INLINE PROFILE UPDATE
# ==========================================


class CareerProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    college: str | None = Field(default=None, max_length=200)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)
    target_role: str | None = Field(default=None, max_length=150)
    degree: str | None = Field(default=None, max_length=100)
    branch: str | None = Field(default=None, max_length=150)
    current_academic_year: str | None = Field(default=None, max_length=50)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    target_placement_date: date | None = None
    opportunity_preference: Literal["Internship", "Full-Time", "Both"] | None = None
    expected_salary_range: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=150)
    headline: str | None = Field(default=None, max_length=200)
    github: str | None = Field(default=None, max_length=500)
    linkedin: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    achievements: list[dict[str, Any]] | None = None
    external_ai_resume_consent: bool | None = None

    @field_validator("github", "linkedin", "portfolio_url")
    @classmethod
    def check_urls(cls, v: str | None) -> str | None:
        return _validate_http_url(v)


class UpcomingCareerEvent(BaseModel):
    application_id: int
    company_name: str
    job_role: str
    event_type: Literal["deadline", "interview", "follow_up"]
    event_date: str
    status: str


class CareerOverviewResponse(BaseModel):
    profile: dict[str, Any]
    readiness_score: int
    readiness_band: str
    readiness_strengths: list[str]
    readiness_gaps: list[str]
    readiness_disclaimer: str
    stats: dict[str, Any]
    upcoming_events: list[UpcomingCareerEvent]
    resume_versions_count: int
    has_uploaded_resume: bool
    uploaded_resume_name: str | None = None
    company_prep_count: int
    next_actions: list[dict[str, str]]
    external_ai_resume_consent: bool


# ==========================================
# RESUME BUILDER & SUGGESTIONS
# ==========================================


class ResumeVersionCreateRequest(BaseModel):
    version_name: str = Field(min_length=1, max_length=150)
    template_key: ResumeTemplateKey = "classic_ats"
    target_role: str | None = Field(default=None, max_length=150)
    is_primary: bool = False
    seed_from_profile: bool = True
    section_order: list[str] | None = None
    content_json: dict[str, Any] | None = None


class ResumeVersionUpdateRequest(BaseModel):
    version_name: str | None = Field(default=None, min_length=1, max_length=150)
    template_key: ResumeTemplateKey | None = None
    target_role: str | None = Field(default=None, max_length=150)
    is_primary: bool | None = None
    section_order: list[str] | None = None
    content_json: dict[str, Any] | None = None


class ResumeSuggestionItem(BaseModel):
    id: str
    section: str
    title: str
    reason: str
    proposed_change: str
    status: Literal["pending", "approved", "dismissed"] = "pending"
    requires_student_approval: bool = True
    patch: dict[str, Any] | None = None


class ResumeSuggestionDecisionRequest(BaseModel):
    decision: Literal["approve", "dismiss"]
    confirm: bool = False


class ResumeBuilderVersionResponse(BaseModel):
    id: int
    user_id: int
    version_name: str
    template_key: str
    target_role: str | None = None
    is_primary: bool
    section_order: list[str]
    content_json: dict[str, Any]
    pending_suggestions: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# JOB DESCRIPTION MATCHING
# ==========================================


class ResumeJdMatchRequest(BaseModel):
    job_title: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    target_role: str | None = Field(default=None, max_length=150)
    job_description: str = Field(min_length=30, max_length=15000)
    resume_version_id: int | None = None
    use_uploaded_pdf: bool = False


class ResumeJdMatchResponse(BaseModel):
    source_label: str
    overall_score: int
    score_breakdown: dict[str, int]
    formula_explanation: str
    honesty_disclaimer: str
    sanitization_notice: str | None = None
    matched_skills: list[str]
    missing_skills: list[str]
    relevant_projects: list[dict[str, Any]]
    matched_keywords: list[str]
    missing_keywords: list[str]
    qualification_gaps: list[str]
    improvement_recommendations: list[str]
    preparation_priorities: list[dict[str, str]]
    engine_source: str


# ==========================================
# PROJECT WORKSPACE & ADD TO RESUME
# ==========================================


class AddProjectToResumeRequest(BaseModel):
    resume_version_id: int
    confirm: bool = False


class ProjectWorkspaceResponse(BaseModel):
    projects: list[dict[str, Any]]
    unimported_milestones: list[dict[str, Any]]
    resume_versions: list[dict[str, Any]]


# ==========================================
# INTERVIEW PREPARATION STUDIO
# ==========================================


class InterviewPracticeAttemptRequest(BaseModel):
    question_key: str = Field(min_length=2, max_length=100)
    written_answer: str = Field(min_length=10, max_length=6000)
    confidence_level: int = Field(ge=1, le=5)
    improvement_notes: str | None = Field(default=None, max_length=2000)
    needs_reattempt: bool = False


class InterviewPracticeAttemptResponse(BaseModel):
    id: int
    question_key: str
    category: str
    difficulty: str
    question_text: str
    written_answer: str
    confidence_level: int
    improvement_notes: str | None = None
    needs_reattempt: bool
    attempt_number: int
    score: int | None = None
    matched_concepts: list[str]
    missed_concepts: list[str]
    reference_answer: str
    feedback: str
    improvement_tips: list[str]
    created_at: datetime


class InterviewStudioResponse(BaseModel):
    categories: list[str]
    questions: list[dict[str, Any]]
    recent_attempts: list[dict[str, Any]]
    weak_reattempt_queue: list[dict[str, Any]]
    category_progress: list[dict[str, Any]]
    communication_sessions_count: int
    honesty_disclaimer: str


# ==========================================
# COMPANY-SPECIFIC PREPARATION
# ==========================================


class CompanyPrepCreateRequest(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    role_title: str = Field(min_length=1, max_length=200)
    application_id: int | None = None
    opportunity_id: int | None = None
    job_description: str | None = Field(default=None, max_length=15000)
    target_date: date | None = None


class CompanyPrepPlanResponse(BaseModel):
    id: int
    user_id: int
    company_name: str
    role_title: str
    application_id: int | None = None
    opportunity_id: int | None = None
    job_description: str | None = None
    target_date: date | None = None
    plan_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
