from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


AttemptStatusType = Literal[
    "not_started",
    "attempted_unable",
    "solved_independently",
    "solved_with_hints",
    "solved_after_solution",
    "needs_revision",
]
AssistanceType = Literal["none", "hints", "editorial", "solution"]
MilestoneStatusType = Literal["planned", "in_progress", "completed"]
SkillLevelType = Literal["Beginner", "Intermediate", "Advanced"]
MasteryBandType = Literal[
    "Not started",
    "Learning",
    "Practising",
    "Needs revision",
    "Demonstrated proficiency",
]


class TrackSummaryResponse(BaseModel):
    slug: str
    label: str
    short_label: str
    tagline: str
    description: str
    enabled: bool
    total_topics: int
    completed_topics: int
    completion_percent: int
    current_topic_slug: str
    current_topic_title: str
    due_revisions_count: int
    recommended_next_action: str


class PreparationOverviewResponse(BaseModel):
    target_role: str | None = None
    daily_study_minutes: int
    enabled_tracks: list[str]
    tracks: list[TrackSummaryResponse]
    total_due_revisions: int
    mastery_methodology: str


class TopicResourceItemResponse(BaseModel):
    key: str
    title: str
    platform: str
    url: str | None = None
    resource_type: str
    estimated_minutes: int
    is_premium: bool
    description: str
    completed: bool
    completed_at: datetime | None = None
    notes: str | None = None
    next_revision_at: datetime | None = None


class CodingAttemptRecordResponse(BaseModel):
    id: int
    problem_key: str
    problem_title: str
    platform: str
    topic_slug: str
    difficulty: str
    attempt_status: str
    attempt_number: int
    time_spent_minutes: int
    assistance_required: str
    personal_difficulty: int
    approach_used: str | None = None
    notes: str | None = None
    attempted_at: datetime
    next_revision_at: datetime | None = None


class TopicProblemItemResponse(BaseModel):
    problem_key: str
    title: str
    platform: str
    platform_problem_id: str
    topic_slug: str
    topic_name: str
    subtopic: str
    difficulty: str
    url: str
    estimated_minutes: int
    prerequisites: list[str]
    is_premium: bool
    latest_status: str
    attempt_count: int
    solved_uniquely: bool
    solved_independently: bool
    last_attempted_at: datetime | None = None
    next_revision_at: datetime | None = None
    revision_due: bool


class TopicMasteryBreakdown(BaseModel):
    classification: MasteryBandType
    score: int
    concept_score: int
    independent_solving_score: int
    difficulty_coverage_score: int
    revision_score: int
    explanation: str


class DevelopmentMilestoneResponse(BaseModel):
    id: int
    topic_slug: str
    project_name: str
    milestone_title: str
    repository_url: str | None = None
    status: str
    notes: str | None = None
    completed_at: datetime | None = None
    created_at: datetime


class CommunicationSessionResponse(BaseModel):
    id: int
    topic_slug: str
    prompt_title: str
    duration_minutes: int
    confidence_rating: int
    improvement_notes: str | None = None
    practiced_at: datetime


class TopicDetailResponse(BaseModel):
    slug: str
    order: int
    track_slug: str
    title: str
    level_band: str
    concept_overview: str
    subtopics: list[str]
    prerequisites: list[dict[str, str]]
    prerequisites_met: bool
    completion_criteria: str
    next_topic_slug: str | None = None
    next_topic_title: str | None = None
    is_current_focus: bool
    mastery: TopicMasteryBreakdown
    resources: list[TopicResourceItemResponse]
    problems: list[TopicProblemItemResponse]
    revision_items_count: int
    recommended_next_action: str


class TrackDetailResponse(BaseModel):
    slug: str
    label: str
    short_label: str
    tagline: str
    description: str
    enabled: bool
    current_level: str
    current_topic_slug: str
    completion_percent: int
    topics: list[TopicDetailResponse]
    development_milestones: list[DevelopmentMilestoneResponse] = []
    communication_sessions: list[CommunicationSessionResponse] = []
    communication_disclaimer: str | None = None


class TrackFocusUpdateRequest(BaseModel):
    topic_slug: str = Field(min_length=2, max_length=80)
    level: SkillLevelType | None = None


class TrackPreferencesUpdateRequest(BaseModel):
    enabled_tracks: list[str] = Field(min_length=1, max_length=6)


class ToggleResourceRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    track_slug: str = Field(min_length=2, max_length=30)
    topic_slug: str = Field(min_length=2, max_length=80)
    resource_key: str = Field(min_length=2, max_length=120)
    completed: bool = True
    notes: str | None = Field(default=None, max_length=1000)
    schedule_revision_days: int | None = Field(default=None, ge=1, le=60)


class ToggleResourceResponse(BaseModel):
    resource_key: str
    topic_slug: str
    completed: bool
    next_revision_at: datetime | None = None
    topic_mastery: TopicMasteryBreakdown
    dashboard_tasks_synced: int


class RecordCodingAttemptRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    problem_key: str = Field(min_length=2, max_length=120)
    attempt_status: AttemptStatusType
    time_spent_minutes: int = Field(default=20, ge=1, le=360)
    assistance_required: AssistanceType = "none"
    personal_difficulty: int = Field(default=3, ge=1, le=5)
    approach_used: str | None = Field(default=None, max_length=250)
    notes: str | None = Field(default=None, max_length=2000)


class EasierProblemRecommendation(BaseModel):
    problem_key: str
    title: str
    topic_slug: str
    difficulty: str
    platform: str
    url: str
    reason: str


class RecordCodingAttemptResponse(BaseModel):
    attempt: CodingAttemptRecordResponse
    topic_mastery: TopicMasteryBreakdown
    revision_schedule_note: str
    prerequisite_recommendation: str | None = None
    easier_problem_recommendation: EasierProblemRecommendation | None = None
    unique_solved_incremented: bool
    dashboard_tasks_synced: int


class DevelopmentMilestoneCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    topic_slug: str = Field(min_length=2, max_length=80)
    project_name: str = Field(min_length=2, max_length=150)
    milestone_title: str = Field(min_length=3, max_length=220)
    repository_url: HttpUrl | None = None
    status: MilestoneStatusType = "in_progress"
    notes: str | None = Field(default=None, max_length=1000)


class DevelopmentMilestoneUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: MilestoneStatusType | None = None
    repository_url: HttpUrl | None = None
    notes: str | None = Field(default=None, max_length=1000)


class CommunicationSessionCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    topic_slug: str = Field(min_length=2, max_length=80)
    prompt_title: str = Field(min_length=3, max_length=220)
    duration_minutes: int = Field(default=15, ge=1, le=180)
    confidence_rating: int = Field(default=3, ge=1, le=5)
    improvement_notes: str | None = Field(default=None, max_length=1500)


class PendingRevisionEntry(BaseModel):
    source_type: str  # coding_attempt | dsa_problem | topic_resource
    key: str
    title: str
    track_slug: str
    topic_slug: str
    topic_name: str
    difficulty: str | None = None
    platform: str | None = None
    url: str | None = None
    urgency: str
    reason: str
    next_revision_at: datetime | None = None


class ExternalProfileComparisonItem(BaseModel):
    platform: str
    username: str
    sync_mode: str
    last_sync_status: str | None = None
    total_solved: int | None = None
    last_synced: datetime | None = None
    profile_url: str
    limitation_note: str


class UnifiedProgressResponse(BaseModel):
    overall_roadmap_completion_percent: int
    track_progress: list[TrackSummaryResponse]

    unique_coding_problems_solved: int
    independently_solved_count: int
    assisted_solutions_count: int
    needs_revision_count: int
    total_coding_attempts: int

    dsa_topic_mastery: list[dict]
    weak_topics: list[dict]
    pending_revisions: list[PendingRevisionEntry]

    weekly_activity_count_7d: int
    active_days_last_7: int
    current_streak_days: int
    development_milestones_completed: int
    communication_sessions_logged: int

    manually_logged_summary: str
    external_profiles: list[ExternalProfileComparisonItem]
    external_sync_disclaimer: str
    mastery_methodology: str


class MentorPreparationContextResponse(BaseModel):
    target_role: str | None = None
    daily_study_minutes: int
    enabled_tracks: list[str]
    track_focus_topics: dict[str, str]
    topic_progress_summary: list[dict]
    recent_coding_attempts: list[CodingAttemptRecordResponse]
    weak_topics: list[dict]
    pending_revisions: list[PendingRevisionEntry]
    recent_activity_labels: list[str]
    provider_mode: str
    deterministic_planning_ready: bool
