from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.ai_assistant import AIProviderStatus


StudyModeType = Literal["standard", "light", "exam_period"]
EngineSourceType = Literal["ai_provider", "deterministic_fallback"]


class MentorActionLink(BaseModel):
    label: str
    target_page: str | None = None
    external_url: str | None = None


class AdaptiveRecommendationItem(BaseModel):
    rule_id: str
    priority: Literal["High", "Medium", "Normal"]
    category: str
    title: str
    reason: str
    fact_basis: str
    action_label: str
    target_page: str
    external_url: str | None = None


class StudentIntelligenceSnapshot(BaseModel):
    target_role: str | None = None
    target_placement_date: date | None = None
    days_until_placement: int | None = None
    daily_study_minutes: int
    study_mode: StudyModeType
    enabled_tracks: list[str]
    disabled_tracks: list[str]
    skill_levels: dict[str, Any]

    overall_roadmap_completion_percent: int
    unique_problems_solved: int
    independently_solved: int
    assisted_solutions: int
    total_coding_attempts: int
    overdue_revisions_count: int
    upcoming_revisions_count: int
    weak_topics: list[str]
    strong_topics: list[str]
    completed_resources_count: int
    development_milestones_completed: int
    communication_sessions_logged: int
    active_days_last_7: int
    current_streak_days: int
    readiness_score: int
    readiness_band: str
    today_completed_tasks: int
    today_pending_tasks: int
    today_skipped_tasks: int
    has_any_history: bool


class MentorIntelligenceOverviewResponse(BaseModel):
    provider_status: AIProviderStatus
    intelligence: StudentIntelligenceSnapshot
    adaptive_recommendations: list[AdaptiveRecommendationItem]
    suggested_prompts: list[str]
    mentor_preferences: dict[str, Any]
    honest_limitations_note: str


class MentorPreferencesUpdateRequest(BaseModel):
    study_mode: StudyModeType | None = None
    daily_study_minutes: int | None = Field(default=None, ge=15, le=480)
    mentor_preferences: dict[str, Any] | None = None


class IntelligentDailyTaskProposal(BaseModel):
    title: str
    track_slug: str
    category: str
    topic: str
    difficulty: str | None = None
    estimated_minutes: int
    platform: str
    resource_url: str | None = None
    source_catalog_key: str | None = None
    source_problem_id: int | None = None
    reason: str
    priority: Literal["High", "Medium", "Normal"]
    is_revision: bool = False


class IntelligentDailyPlanRequest(BaseModel):
    available_minutes: int | None = Field(default=None, ge=15, le=480)
    study_mode: StudyModeType | None = None
    apply_to_dashboard: bool = False


class IntelligentDailyPlanResponse(BaseModel):
    study_mode: StudyModeType
    requested_minutes: int
    effective_budget_minutes: int
    total_planned_minutes: int
    preserved_completed_count: int
    preserved_completed_minutes: int
    engine_source: EngineSourceType
    summary: str
    tasks: list[IntelligentDailyTaskProposal]
    applied_to_dashboard: bool
    dashboard_tasks_created: int


class MentorChatMessageResponse(BaseModel):
    id: int
    session_id: int
    role: Literal["user", "assistant"]
    content: str
    provider: str | None = None
    model_name: str | None = None
    engine_source: EngineSourceType | None = None
    recorded_facts: list[str] = []
    recommendations: list[str] = []
    action_links: list[MentorActionLink] = []
    created_at: datetime


class MentorChatSessionSummary(BaseModel):
    id: int
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class MentorChatSessionDetail(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MentorChatMessageResponse]


class MentorChatSendRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: int | None = None
    message: str = Field(min_length=1, max_length=2000)


class MentorChatSendResponse(BaseModel):
    session_id: int
    session_title: str
    user_message: MentorChatMessageResponse
    assistant_message: MentorChatMessageResponse
    engine_source: EngineSourceType
    provider_label: str
    fallback_used: bool
    provider_note: str | None = None


class DSAGuidanceRequest(BaseModel):
    problem_key: str = Field(min_length=2, max_length=120)
    stage: int = Field(ge=1, le=6)
    explicit_solution_confirmed: bool = False


class DSAGuidanceResponse(BaseModel):
    problem_key: str
    problem_title: str
    platform: str
    difficulty: str
    topic_name: str
    problem_url: str
    stage: int
    stage_label: str
    guidance_content: str
    next_stage: int | None = None
    next_stage_label: str | None = None
    engine_source: EngineSourceType
    provider_label: str
    attempt_record_note: str


class WeeklyReviewResponse(BaseModel):
    period_label: str
    previous_period_label: str
    has_previous_week_data: bool

    completed_tasks_7d: int
    completed_tasks_prev_7d: int
    unique_problems_solved_total: int
    problems_attempted_7d: int
    problems_attempted_prev_7d: int
    independent_solving_percent: int | None = None
    assisted_solving_percent: int | None = None
    active_days_7d: int
    current_streak_days: int
    completed_milestones_total: int
    communication_sessions_7d: int
    pending_revisions_count: int

    topic_mastery_highlights: list[dict[str, Any]]
    areas_requiring_improvement: list[str]
    next_week_priorities: list[str]
    comparison_note: str
    engine_source: EngineSourceType
