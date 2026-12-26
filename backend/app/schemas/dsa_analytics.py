from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DSATargetUpdate(BaseModel):
    daily_target: int = Field(ge=1, le=50)
    weekly_target: int = Field(ge=1, le=200)
    monthly_target: int = Field(ge=1, le=1000)
    total_target: int = Field(ge=1, le=5000)
    target_easy_pct: int = Field(ge=0, le=100)
    target_medium_pct: int = Field(ge=0, le=100)
    target_hard_pct: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def validate_difficulty_mix(self) -> "DSATargetUpdate":
        if self.target_easy_pct + self.target_medium_pct + self.target_hard_pct != 100:
            raise ValueError(
                "Target Easy, Medium, and Hard percentages must add up to 100%."
            )
        return self


class DSATargetResponse(BaseModel):
    daily_target: int
    weekly_target: int
    monthly_target: int
    total_target: int
    target_easy_pct: int
    target_medium_pct: int
    target_hard_pct: int
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class TargetProgressItem(BaseModel):
    label: str
    completed: int
    target: int
    progress_percent: int


class TopicPerformanceItem(BaseModel):
    topic: str
    total: int
    solved: int
    attempted: int
    revision: int
    easy_solved: int
    medium_solved: int
    hard_solved: int
    completion_rate: int
    mastery_score: int
    strength_band: Literal["Strong", "Developing", "Weak"]


class WeakTopicItem(BaseModel):
    topic: str
    mastery_score: int
    solved: int
    total: int
    revision_count: int
    reasons: list[str]
    recommended_action: str


class DifficultyPerformanceItem(BaseModel):
    difficulty: Literal["Easy", "Medium", "Hard"]
    tracked: int
    solved: int
    attempted: int
    revision: int
    actual_share_percent: int
    target_share_percent: int
    gap_percent: int


class WeeklyProgressPoint(BaseModel):
    week_label: str
    week_start: str
    solved: int
    target: int
    easy: int
    medium: int
    hard: int


class MonthlyProgressPoint(BaseModel):
    month_label: str
    month_key: str
    solved: int
    target: int
    easy: int
    medium: int
    hard: int


class DailyConsistencyPoint(BaseModel):
    date: str
    label: str
    solved: int
    activities: int


class CodingConsistencyMetrics(BaseModel):
    consistency_score: int
    active_days_last_7: int
    active_days_last_30: int
    current_streak_days: int
    longest_streak_days: int
    solved_today: int
    solved_last_7_days: int
    solved_last_30_days: int
    daily_series_30d: list[DailyConsistencyPoint]


class RevisionQueueItem(BaseModel):
    problem_id: int
    title: str
    topic: str
    difficulty: str
    status: str
    problem_link: str | None
    revision_count: int
    confidence_level: int | None
    last_revised_at: datetime | None
    next_revision_at: datetime
    urgency: Literal["Overdue", "Due today", "Upcoming"]
    days_until_due: int
    reason: str


class RevisionLogRequest(BaseModel):
    confidence: int = Field(
        ge=1,
        le=5,
        description="Self-assessed recall confidence: 1 (Forgot) to 5 (Mastered).",
    )
    notes: str | None = Field(default=None, max_length=2000)


class RevisionLogResponse(BaseModel):
    problem_id: int
    title: str
    status: str
    revision_count: int
    confidence_level: int
    last_revised_at: datetime
    next_revision_at: datetime
    interval_days: int
    message: str


class ProblemRecommendationItem(BaseModel):
    kind: Literal["existing_problem", "practice_suggestion"]
    problem_id: int | None = None
    title: str
    topic: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    problem_link: str | None = None
    priority: Literal["High", "Medium", "Normal"]
    reason: str


class MetricMethodologyItem(BaseModel):
    metric: str
    formula: str
    explanation: str


class DSAAnalyticsOverview(BaseModel):
    total_tracked: int
    solved_count: int
    attempted_count: int
    revision_status_count: int
    completion_rate: int
    external_profiles_solved: int
    due_revisions_count: int
    targets: DSATargetResponse
    target_progress: list[TargetProgressItem]
    topic_analysis: list[TopicPerformanceItem]
    weak_topics: list[WeakTopicItem]
    uncovered_core_topics: list[str]
    difficulty_analysis: list[DifficultyPerformanceItem]
    weekly_progress: list[WeeklyProgressPoint]
    monthly_progress: list[MonthlyProgressPoint]
    consistency: CodingConsistencyMetrics
    revision_queue: list[RevisionQueueItem]
    recommendations: list[ProblemRecommendationItem]
    methodology: list[MetricMethodologyItem]
