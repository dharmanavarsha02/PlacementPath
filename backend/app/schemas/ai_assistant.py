from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AIProviderStatus(BaseModel):
    active_provider: str
    configured_mode: str
    model_name: str | None = None
    ai_enabled: bool
    fallback_available: bool = True
    status_label: str
    note: str


class PreparationSnapshot(BaseModel):
    target_role: str
    dsa_solved: int
    dsa_tracked: int
    dsa_completion_rate: int
    consistency_score: int
    current_streak_days: int
    due_revisions: int
    weak_topics: list[str]
    skills_total: int
    skills_completed: int
    avg_skill_proficiency: int
    roadmap_completed: int
    roadmap_total: int
    applications_total: int
    applications_active: int
    interview_questions_completed: int
    projects_count: int
    has_resume: bool
    external_coding_solved: int


class PriorityActionItem(BaseModel):
    category: Literal["DSA", "Revision", "Skills", "Roadmap", "Portfolio", "Interviews"]
    priority: Literal["High", "Medium", "Normal"]
    title: str
    detail: str
    target_page: str


class AssistantOverviewResponse(BaseModel):
    provider_status: AIProviderStatus
    snapshot: PreparationSnapshot
    mentor_summary: str
    priority_actions: list[PriorityActionItem]
    suggested_prompts: list[str]


class DailyPlanRequest(BaseModel):
    available_minutes: int = Field(default=120, ge=30, le=600)
    focus: Literal["balanced", "dsa", "skills", "interviews", "revision"] = "balanced"


class DailyPlanBlock(BaseModel):
    order: int
    category: Literal["Revision", "DSA", "Skills", "Interviews", "Portfolio"]
    title: str
    duration_minutes: int
    priority: Literal["High", "Medium", "Normal"]
    reason: str
    actionable_steps: list[str]


class DailyPlanResponse(BaseModel):
    target_role: str
    focus: str
    total_minutes: int
    summary: str
    blocks: list[DailyPlanBlock]


class ApplyDailyPlanRequest(BaseModel):
    tasks: list[str] = Field(min_length=1, max_length=12)


class ApplyDailyPlanResponse(BaseModel):
    created_count: int
    message: str


class SkillResourceItem(BaseModel):
    title: str
    url: str
    source_type: str


class SkillGapItem(BaseModel):
    skill_name: str
    importance: Literal["Core", "Recommended"]
    status: Literal["Missing", "Needs Improvement", "Strong"]
    current_proficiency: int | None = None
    target_proficiency: int
    practice_task: str
    resources: list[SkillResourceItem]


class SkillGapAnalysisResponse(BaseModel):
    target_role: str
    available_roles: list[str]
    coverage_percent: int
    strong_count: int
    needs_improvement_count: int
    missing_count: int
    benchmark_note: str
    skills: list[SkillGapItem]


class DynamicRoadmapRequest(BaseModel):
    duration_weeks: int = Field(default=6, ge=2, le=16)
    hours_per_day: int = Field(default=2, ge=1, le=10)
    target_role: str | None = Field(default=None, max_length=150)


class RoadmapMilestoneProposal(BaseModel):
    week_number: int
    title: str
    description: str
    focus_area: Literal["DSA", "Skills", "Projects", "Interviews", "Revision"]
    estimated_hours: int
    already_in_roadmap: bool = False


class DynamicRoadmapResponse(BaseModel):
    target_role: str
    duration_weeks: int
    hours_per_day: int
    adaptation_summary: str
    milestones: list[RoadmapMilestoneProposal]


class ApplyRoadmapRequest(BaseModel):
    milestones: list[RoadmapMilestoneProposal] = Field(min_length=1, max_length=24)


class ApplyRoadmapResponse(BaseModel):
    created_count: int
    skipped_duplicates: int
    message: str


class IntelligentDSARecommendation(BaseModel):
    kind: Literal["existing_problem", "practice_suggestion"]
    problem_id: int | None = None
    title: str
    topic: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    problem_link: str | None = None
    priority: Literal["High", "Medium", "Normal"]
    reason: str


class IntelligentDSARecommendationsResponse(BaseModel):
    weak_topics: list[str]
    mastered_topics_excluded: list[str]
    due_revisions_count: int
    guidance: str
    recommendations: list[IntelligentDSARecommendation]


class ChatSessionSummary(BaseModel):
    id: int
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    id: int
    session_id: int
    role: Literal["user", "assistant"]
    content: str
    provider: str | None = None
    model_name: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatSessionDetailResponse(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageResponse]


class ChatSendRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: int | None = None
    message: str = Field(min_length=1, max_length=2000)


class ChatSendResponse(BaseModel):
    session_id: int
    session_title: str
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
    fallback_used: bool
    provider_note: str | None = None
