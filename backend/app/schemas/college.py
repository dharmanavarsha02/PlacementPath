from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl


UserRole = Literal["student", "faculty", "admin"]
FacultyTaskType = Literal[
    "dsa_practice",
    "learning_milestone",
    "interview_prep",
    "resume_action",
]
TaskCompletionStatus = Literal["Pending", "In Progress", "Completed"]


# ==========================================
# ADMIN & COLLEGE STRUCTURE SCHEMAS
# ==========================================

class CollegeSummary(BaseModel):
    id: int
    name: str
    code: str
    domain: str | None = None


class DepartmentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=30)


class DepartmentResponse(BaseModel):
    id: int
    college_id: int
    name: str
    code: str
    batches_count: int = 0
    students_count: int = 0


class BatchCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    department_id: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=120)
    graduation_year: int = Field(ge=1900, le=2100)


class BatchResponse(BaseModel):
    id: int
    college_id: int
    department_id: int
    department_name: str
    name: str
    graduation_year: int
    sections_count: int = 0
    students_count: int = 0


class SectionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    batch_id: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=60)


class SectionResponse(BaseModel):
    id: int
    college_id: int
    batch_id: int
    batch_name: str
    name: str
    students_count: int = 0


class EnrollmentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    student_email: EmailStr
    department_id: int = Field(ge=1)
    batch_id: int = Field(ge=1)
    section_id: int | None = Field(default=None, ge=1)
    roll_number: str | None = Field(default=None, max_length=60)


class EnrollmentResponse(BaseModel):
    id: int
    student_id: int
    student_name: str
    student_email: str
    department_id: int
    department_name: str
    batch_id: int
    batch_name: str
    section_id: int | None = None
    section_name: str | None = None
    roll_number: str | None = None
    share_progress_with_faculty: bool
    enrolled_at: datetime


class FacultyAssignmentCreate(BaseModel):
    faculty_user_id: int = Field(ge=1)
    batch_id: int = Field(ge=1)
    section_id: int | None = Field(default=None, ge=1)


class FacultyAssignmentResponse(BaseModel):
    id: int
    faculty_id: int
    faculty_name: str
    faculty_email: str
    department_id: int
    department_name: str
    batch_id: int
    batch_name: str
    section_id: int | None = None
    section_name: str | None = None
    created_at: datetime


class AdminUserSummary(BaseModel):
    id: int
    name: str
    email: str
    role: str
    college_id: int | None = None
    is_active: bool
    target_role: str | None = None
    enrolled_batch: str | None = None


class UserRoleUpdateRequest(BaseModel):
    role: UserRole
    is_active: bool | None = None


class UserOnboardRoleRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    role: UserRole


class AuditLogItem(BaseModel):
    id: int
    actor_email: str
    actor_role: str
    action: str
    target_type: str
    target_id: str | None = None
    details: dict[str, Any]
    created_at: datetime


class AdminOverviewResponse(BaseModel):
    college: CollegeSummary
    departments: list[DepartmentResponse]
    batches: list[BatchResponse]
    sections: list[SectionResponse]
    users: list[AdminUserSummary]
    enrollments: list[EnrollmentResponse]
    faculty_assignments: list[FacultyAssignmentResponse]
    audit_logs: list[AuditLogItem]


# ==========================================
# FACULTY TASKS & ANALYTICS SCHEMAS
# ==========================================

class FacultyTaskCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    batch_id: int = Field(ge=1)
    section_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=3, max_length=220)
    description: str | None = Field(default=None, max_length=4000)
    task_type: FacultyTaskType = "dsa_practice"
    topic: str | None = Field(default=None, max_length=100)
    resource_url: HttpUrl | None = None
    due_date: date | None = None


class FacultyTaskResponse(BaseModel):
    id: int
    batch_id: int
    batch_name: str
    section_id: int | None = None
    section_name: str | None = None
    assigned_by_name: str
    title: str
    description: str | None = None
    task_type: str
    topic: str | None = None
    resource_url: str | None = None
    due_date: date | None = None
    assigned_students_count: int
    completed_count: int
    in_progress_count: int
    pending_count: int
    completion_rate: int
    created_at: datetime


class ReadinessDistributionItem(BaseModel):
    band: str
    count: int


class GapFrequencyItem(BaseModel):
    name: str
    affected_students: int
    affected_percent: int


class BatchAnalyticsSummary(BaseModel):
    batch_id: int
    batch_name: str
    department_name: str
    graduation_year: int
    students_count: int
    consented_count: int
    avg_readiness_score: int
    avg_dsa_solved: float
    avg_consistency_score: int
    avg_skill_proficiency: int
    avg_interview_score: int | None = None
    support_needed_count: int


class FacultyStudentProgressRow(BaseModel):
    """Privacy-safe academic progress summary — excludes resumes, chats, and private notes."""

    student_id: int
    student_name: str
    roll_number: str | None = None
    department_name: str
    batch_id: int
    batch_name: str
    section_name: str | None = None
    target_role: str
    dsa_solved: int
    consistency_score: int
    current_streak_days: int
    avg_skill_proficiency: int
    mock_sessions_completed: int
    mock_average_score: int | None = None
    resume_readiness_score: int
    overall_readiness_score: int
    readiness_band: str
    assigned_tasks_completed: int
    assigned_tasks_total: int
    needs_support: bool
    support_reasons: list[str]


class AuthorizedScopeBatch(BaseModel):
    batch_id: int
    batch_name: str
    department_name: str
    section_id: int | None = None
    section_name: str | None = None


class FacultyOverviewResponse(BaseModel):
    college: CollegeSummary
    viewer_role: str
    authorized_scope: list[AuthorizedScopeBatch]
    total_authorized_students: int
    consented_students_count: int
    privacy_opted_out_count: int
    avg_readiness_score: int
    avg_dsa_solved: float
    avg_consistency_score: int
    avg_interview_score: int | None = None
    support_needed_count: int
    readiness_distribution: list[ReadinessDistributionItem]
    batch_summaries: list[BatchAnalyticsSummary]
    topic_gaps: list[GapFrequencyItem]
    skill_gaps: list[GapFrequencyItem]
    students: list[FacultyStudentProgressRow]
    tasks: list[FacultyTaskResponse]
    privacy_notice: str


# ==========================================
# STUDENT COLLEGE ENROLLMENT & ASSIGNED TASKS
# ==========================================

class StudentAssignedTaskItem(BaseModel):
    task_id: int
    title: str
    description: str | None = None
    task_type: str
    topic: str | None = None
    resource_url: str | None = None
    due_date: date | None = None
    assigned_by_name: str
    batch_name: str
    section_name: str | None = None
    status: str
    submission_note: str | None = None
    completed_at: datetime | None = None
    created_at: datetime


class StudentTaskUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: TaskCompletionStatus
    submission_note: str | None = Field(default=None, max_length=1500)


class StudentPrivacyUpdateRequest(BaseModel):
    share_progress_with_faculty: bool


class StudentCollegeOverviewResponse(BaseModel):
    enrolled: bool
    college_name: str | None = None
    college_code: str | None = None
    department_name: str | None = None
    batch_name: str | None = None
    section_name: str | None = None
    roll_number: str | None = None
    share_progress_with_faculty: bool = True
    tasks: list[StudentAssignedTaskItem]
