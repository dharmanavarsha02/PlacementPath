from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ResumeAnalyzeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    target_role: str | None = Field(default=None, max_length=150)
    job_title: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=15000)


class SectionSnapshot(BaseModel):
    present: bool
    items: list[str]


class ResumeSectionsDetected(BaseModel):
    education: SectionSnapshot
    experience: SectionSnapshot
    projects: SectionSnapshot
    certifications: SectionSnapshot
    skills_section_present: bool
    has_github_link: bool
    has_linkedin_link: bool
    has_email: bool
    quantified_metrics_count: int
    action_verbs_count: int


class ResumeSuggestionItem(BaseModel):
    category: Literal["Skills", "Keywords", "Structure", "Impact", "Formatting"]
    priority: Literal["High", "Medium", "Normal"]
    title: str
    detail: str


class ResumeLearningRecommendation(BaseModel):
    skill_name: str
    task_title: str
    task_description: str
    recommended_week: int
    already_in_skills: bool = False
    already_in_roadmap: bool = False


class ScoreComponentBreakdown(BaseModel):
    label: str
    weight_percent: int
    score: int
    weighted_contribution: float
    explanation: str


class ResumeAnalysisResponse(BaseModel):
    id: int
    version_number: int
    resume_name: str
    resume_sha256: str
    page_count: int
    word_count: int
    target_role: str
    job_title: str | None
    job_description_excerpt: str | None

    overall_score: int
    skill_match_score: int
    keyword_match_score: int
    structure_score: int
    impact_score: int
    score_breakdown: list[ScoreComponentBreakdown]

    extracted_skills: list[str]
    sections_detected: ResumeSectionsDetected
    matched_skills: list[str]
    missing_skills: list[str]
    matched_keywords: list[str]
    missing_keywords: list[str]
    suggestions: list[ResumeSuggestionItem]
    learning_recommendations: list[ResumeLearningRecommendation]

    analysis_provider: str
    disclaimer: str
    created_at: datetime


class ResumeAnalysisHistoryItem(BaseModel):
    id: int
    version_number: int
    resume_name: str
    resume_sha256: str
    target_role: str
    job_title: str | None
    overall_score: int
    skill_match_score: int
    keyword_match_score: int
    structure_score: int
    impact_score: int
    matched_skills_count: int
    missing_skills_count: int
    extracted_skills_count: int
    created_at: datetime


class ResumeAnalyzerStatusResponse(BaseModel):
    has_uploaded_resume: bool
    resume_name: str | None = None
    default_target_role: str
    available_roles: list[str]
    analyses_count: int
    latest_analysis: ResumeAnalysisResponse | None = None
    history: list[ResumeAnalysisHistoryItem]


class ResumeVersionComparisonResponse(BaseModel):
    base_version: ResumeAnalysisHistoryItem
    target_version: ResumeAnalysisHistoryItem
    resume_file_changed: bool
    overall_delta: int
    skill_match_delta: int
    keyword_match_delta: int
    structure_delta: int
    impact_delta: int
    newly_added_skills: list[str]
    removed_skills: list[str]
    resolved_missing_skills: list[str]
    remaining_missing_skills: list[str]
    newly_detected_sections: list[str]
    summary: str


class ApplyMissingSkillRequest(BaseModel):
    skill_name: str = Field(min_length=1, max_length=100)


class ApplyLearningTaskRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    week_number: int = Field(default=1, ge=1, le=52)
