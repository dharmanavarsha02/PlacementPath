from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


SkillLevel = Literal["Beginner", "Intermediate", "Advanced"]
OpportunityPreference = Literal["Internship", "Full-Time", "Both"]
DailyTaskActionType = Literal["complete", "undo", "skip", "reschedule"]


class SkillAssessmentPayload(BaseModel):
    programming_languages: list[str] = Field(default_factory=list, max_length=15)
    dsa_level: SkillLevel = "Beginner"
    development_level: SkillLevel = "Beginner"
    ai_tech_level: SkillLevel = "Beginner"
    aptitude_level: SkillLevel = "Beginner"
    communication_level: SkillLevel = "Intermediate"


class ExternalProfilesStepPayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    leetcode_username: str | None = Field(default=None, max_length=100)
    hackerrank_username: str | None = Field(default=None, max_length=100)
    geeksforgeeks_username: str | None = Field(default=None, max_length=100)
    github_url: str | None = Field(default=None, max_length=500)
    linkedin_url: str | None = Field(default=None, max_length=500)


class OnboardingProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # Step 1: Academic Profile
    name: str | None = Field(default=None, min_length=1, max_length=150)
    college: str | None = Field(default=None, max_length=255)
    degree: str | None = Field(default=None, max_length=100)
    branch: str | None = Field(default=None, max_length=150)
    graduation_year: int | None = Field(default=None, ge=1900, le=2100)
    current_academic_year: str | None = Field(default=None, max_length=50)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)

    # Step 2: Career Goals
    target_role: str | None = Field(default=None, max_length=150)
    target_placement_date: date | None = None
    preferred_industries: list[str] | None = Field(default=None, max_length=10)
    expected_salary_range: str | None = Field(default=None, max_length=80)
    opportunity_preference: OpportunityPreference | None = None

    # Step 3: Current Skills
    skill_assessment: SkillAssessmentPayload | None = None

    # Step 4: External Profiles (optional)
    external_profiles: ExternalProfilesStepPayload | None = None

    # Step 5: Study Availability
    daily_study_minutes: int | None = Field(default=None, ge=15, le=480)
    preferred_study_days: list[str] | None = Field(default=None, max_length=7)
    enabled_tracks: list[str] | None = Field(default=None, min_length=1, max_length=6)
    priority_subjects: list[str] | None = Field(default=None, max_length=10)
    existing_prep_notes: str | None = Field(default=None, max_length=2000)

    onboarding_step: int | None = Field(default=None, ge=1, le=5)


class TrackOptionResponse(BaseModel):
    slug: str
    label: str
    short_label: str
    description: str


class OnboardingProfileResponse(BaseModel):
    name: str
    email: str
    college: str | None = None
    degree: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    current_academic_year: str | None = None
    cgpa: float | None = None

    target_role: str | None = None
    target_placement_date: date | None = None
    preferred_industries: list[str]
    expected_salary_range: str | None = None
    opportunity_preference: str

    skill_assessment: SkillAssessmentPayload
    external_profiles: ExternalProfilesStepPayload

    daily_study_minutes: int
    preferred_study_days: list[str]
    enabled_tracks: list[str]
    priority_subjects: list[str]
    existing_prep_notes: str | None = None

    onboarding_completed: bool
    onboarding_step: int
    has_existing_data: bool
    available_tracks: list[TrackOptionResponse]
    available_roles: list[str]


class OnboardingCompleteResponse(BaseModel):
    onboarding_completed: bool
    roadmap_tasks_created: int
    today_tasks_created: int
    skills_seeded: int
    message: str


class ActionableDailyTaskResponse(BaseModel):
    id: int
    title: str
    due_date: date
    completed: bool
    completed_at: datetime | None = None
    category: str
    track_slug: str | None = None
    topic: str | None = None
    difficulty: str | None = None
    estimated_minutes: int
    platform: str
    resource_url: str | None = None
    status: str
    source_problem_id: int | None = None
    source_catalog_key: str | None = None
    ai_generated: bool


class CustomDailyTaskCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=2, max_length=255)
    category: str = Field(default="Personal", min_length=2, max_length=60)
    track_slug: str | None = Field(default="personal", max_length=30)
    topic: str | None = Field(default=None, max_length=100)
    difficulty: str | None = Field(default=None, max_length=20)
    estimated_minutes: int = Field(default=30, ge=5, le=240)
    platform: str = Field(default="Personal Task", min_length=2, max_length=80)
    resource_url: HttpUrl | None = None
    due_date: date | None = None


class DailyTaskActionRequest(BaseModel):
    action: DailyTaskActionType
    reschedule_date: date | None = None


class PlanCustomizeRequest(BaseModel):
    daily_study_minutes: int = Field(ge=15, le=480)
    enabled_tracks: list[str] = Field(min_length=1, max_length=6)
    regenerate_today: bool = True


class UpcomingRevisionSummary(BaseModel):
    problem_id: int
    title: str
    topic: str
    difficulty: str
    problem_link: str | None = None
    urgency: str
    reason: str


class CurrentFocusResponse(BaseModel):
    topic: str
    track_label: str
    next_task_id: int | None = None
    next_task_title: str | None = None
    next_task_platform: str | None = None
    next_task_url: str | None = None
    cta_label: str
    target_page: str


class WeeklyPrepSummaryResponse(BaseModel):
    tasks_completed_7d: int
    manually_logged_dsa_solved: int
    external_synced_dsa_solved: int
    external_sync_note: str
    active_days_last_7: int
    current_streak_days: int


class MentorDailyAdviceResponse(BaseModel):
    headline: str
    message: str
    provider_mode: str
    provider_label: str
    suggested_question: str
    reason_for_recommendation: str | None = None
    weak_topic_alert: str | None = None
    weekly_insight: str | None = None
    suggested_next_action: str | None = None
    target_page: str = "AI Mentor"


class CareerPulseEventItem(BaseModel):
    application_id: int
    company_name: str
    job_role: str
    event_type: str
    event_date: str
    status: str


class DashboardCareerPulseResponse(BaseModel):
    upcoming_deadlines: list[CareerPulseEventItem] = Field(default_factory=list)
    scheduled_interviews: list[CareerPulseEventItem] = Field(default_factory=list)
    resume_priority: str
    saved_opportunities_count: int = 0
    active_company_plans: list[dict[str, Any]] = Field(default_factory=list)
    readiness_score: int = 0
    readiness_band: str = "Getting Started"


class TodayCommandCentreResponse(BaseModel):
    today_date: date
    student_name: str
    target_role: str | None = None
    target_placement_date: date | None = None
    days_until_placement: int | None = None
    onboarding_completed: bool
    has_existing_data: bool
    daily_study_minutes: int
    enabled_tracks: list[str]
    available_tracks: list[TrackOptionResponse]

    tasks: list[ActionableDailyTaskResponse]
    completed_count: int
    active_count: int
    completion_percent: int
    estimated_remaining_minutes: int
    total_planned_minutes: int

    current_focus: CurrentFocusResponse
    upcoming_revisions: list[UpcomingRevisionSummary]
    weekly_summary: WeeklyPrepSummaryResponse
    mentor_advice: MentorDailyAdviceResponse
    career_pulse: DashboardCareerPulseResponse | None = None
