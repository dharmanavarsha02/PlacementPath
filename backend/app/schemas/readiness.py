from datetime import date, datetime
from pydantic import BaseModel


class PillarMetricItem(BaseModel):
    label: str
    value: str


class ReadinessPillarItem(BaseModel):
    key: str
    name: str
    weight_percent: int
    score: int
    weighted_contribution: float
    status: str  # "Strong" | "Developing" | "Needs Focus" | "Not Started"
    summary: str
    formula: str
    metrics: list[PillarMetricItem]
    target_page: str
    action_label: str


class ReadinessRecommendationItem(BaseModel):
    priority: str  # "High" | "Medium" | "Low"
    pillar: str
    title: str
    reason: str
    estimated_impact: str
    action_label: str
    target_page: str


class ReadinessHistoryPoint(BaseModel):
    snapshot_date: date
    label: str
    overall_score: int
    readiness_band: str
    target_role: str
    pillar_scores: dict[str, int]


class PlacementReadinessResponse(BaseModel):
    target_role: str
    available_roles: list[str]
    overall_score: int
    readiness_band: str
    score_delta: int | None = None
    pillars: list[ReadinessPillarItem]
    strengths: list[str]
    focus_areas: list[str]
    recommendations: list[ReadinessRecommendationItem]
    history: list[ReadinessHistoryPoint]
    formula_summary: str
    disclaimer: str
    computed_at: datetime
