from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


InterviewCategory = Literal[
    "Mixed",
    "Java",
    "DSA",
    "DBMS",
    "OS",
    "Computer Networks",
    "OOP",
    "Behavioral & HR",
]

InterviewDifficulty = Literal["Mixed", "Beginner", "Intermediate", "Advanced"]


class MockSessionCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    target_role: str | None = Field(default=None, max_length=150)
    category: InterviewCategory = "Mixed"
    difficulty: InterviewDifficulty = "Mixed"
    question_count: int = Field(default=5, ge=2, le=10)


class MockAnswerSubmitRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    user_answer: str = Field(min_length=5, max_length=5000)


class MockInterviewAnswerResponse(BaseModel):
    id: int
    question_order: int
    question_key: str
    category: str
    difficulty: str
    question_text: str
    user_answer: str | None = None
    score: int | None = None
    concept_coverage_score: int | None = None
    clarity_structure_score: int | None = None
    depth_examples_score: int | None = None
    matched_concepts: list[str]
    missed_concepts: list[str]
    feedback: str | None = None
    improvement_tips: list[str]
    reference_answer: str | None = None
    evaluation_provider: str | None = None
    answered_at: datetime | None = None


class MockInterviewSessionResponse(BaseModel):
    id: int
    target_role: str
    category: str
    difficulty: str
    status: Literal["in_progress", "completed"]
    total_questions: int
    answered_questions: int
    average_score: int | None = None
    overall_feedback: str | None = None
    strengths: list[str]
    improvement_areas: list[str]
    evaluation_provider: str
    started_at: datetime
    completed_at: datetime | None = None
    answers: list[MockInterviewAnswerResponse]


class MockInterviewSessionSummary(BaseModel):
    id: int
    target_role: str
    category: str
    difficulty: str
    status: Literal["in_progress", "completed"]
    total_questions: int
    answered_questions: int
    average_score: int | None = None
    started_at: datetime
    completed_at: datetime | None = None


class CategoryPerformanceItem(BaseModel):
    category: str
    questions_answered: int
    average_score: int
    band: Literal["Strong", "Developing", "Needs Focus"]


class SessionTrendPoint(BaseModel):
    session_label: str
    session_id: int
    category: str
    average_score: int
    completed_at: str


class InterviewCatalogQuestionResponse(BaseModel):
    key: str
    category: str
    difficulty: str
    question: str
    reference_answer: str
    key_concepts: list[str]


class InterviewAnalyticsResponse(BaseModel):
    default_target_role: str
    available_roles: list[str]
    available_categories: list[str]
    total_sessions: int
    completed_sessions: int
    total_evaluated_answers: int
    overall_average_score: int | None = None
    best_session_score: int | None = None
    weakest_category: str | None = None
    category_performance: list[CategoryPerformanceItem]
    score_trend: list[SessionTrendPoint]
    recent_sessions: list[MockInterviewSessionSummary]
    rubric_note: str
