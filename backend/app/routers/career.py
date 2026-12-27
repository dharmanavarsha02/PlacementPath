from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter
from app.database import get_db
from app.models.user import User
from app.schemas.career import (
    AddProjectToResumeRequest,
    CareerOverviewResponse,
    CareerProfileUpdateRequest,
    CompanyPrepCreateRequest,
    CompanyPrepPlanResponse,
    InterviewPracticeAttemptRequest,
    InterviewPracticeAttemptResponse,
    InterviewStudioResponse,
    ProjectWorkspaceResponse,
    ResumeBuilderVersionResponse,
    ResumeJdMatchRequest,
    ResumeJdMatchResponse,
    ResumeSuggestionDecisionRequest,
    ResumeVersionCreateRequest,
    ResumeVersionUpdateRequest,
)
from app.schemas.portfolio import ProjectResponse
from app.services.career_service import (
    _get_owned_resume_version,
    add_project_to_resume_version,
    build_career_overview,
    build_interview_studio,
    build_project_workspace,
    create_company_prep_plan,
    create_resume_version,
    decide_resume_suggestion,
    delete_company_prep_plan,
    delete_resume_version,
    generate_resume_suggestions,
    import_milestone_to_project,
    list_company_prep_plans,
    list_resume_versions,
    match_resume_with_jd,
    record_interview_practice_attempt,
    update_career_profile,
    update_resume_version,
)
from app.services.resume_pdf_service import build_ats_resume_pdf


router = APIRouter(
    prefix="/career",
    tags=["Career Hub Consolidation"],
)


def _enforce_rate_limit(bucket: str, user_id: int, max_requests: int) -> None:
    allowed, retry_after = rate_limiter.check_and_record(
        bucket=bucket,
        user_id=user_id,
        max_requests=max_requests,
        window_seconds=600,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Wait {retry_after} seconds before trying again.",
            headers={"Retry-After": str(retry_after)},
        )


# ==========================================
# CAREER OVERVIEW & INLINE PROFILE
# ==========================================


@router.get("/overview", response_model=CareerOverviewResponse)
def get_career_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_career_overview(db, current_user)


@router.put("/profile", response_model=CareerOverviewResponse)
def put_career_profile(
    payload: CareerProfileUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_career_profile(db, current_user, payload)


# ==========================================
# RESUME BUILDER & PDF EXPORT
# ==========================================


@router.get("/resumes", response_model=list[ResumeBuilderVersionResponse])
def get_resume_versions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_resume_versions(db, current_user)


@router.post("/resumes", response_model=ResumeBuilderVersionResponse, status_code=201)
def post_resume_version(
    payload: ResumeVersionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_resume_version(db, current_user, payload)


@router.put("/resumes/{version_id}", response_model=ResumeBuilderVersionResponse)
def put_resume_version(
    version_id: int,
    payload: ResumeVersionUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_resume_version(db, current_user, version_id, payload)


@router.delete("/resumes/{version_id}", status_code=204)
def remove_resume_version(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_resume_version(db, current_user, version_id)
    return Response(status_code=204)


@router.get("/resumes/{version_id}/export-pdf")
def export_resume_pdf(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit("career_pdf_export", current_user.id, 30)
    version = _get_owned_resume_version(db, version_id, current_user.id)
    pdf_bytes = build_ats_resume_pdf(
        content=version.content_json or {},
        section_order=version.section_order,
        template_key=version.template_key,
    )
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in version.version_name).strip("_") or "resume"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/resumes/{version_id}/suggestions", response_model=ResumeBuilderVersionResponse)
def post_resume_suggestions(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit("career_resume_suggestions", current_user.id, 25)
    return generate_resume_suggestions(db, current_user, version_id)


@router.post(
    "/resumes/{version_id}/suggestions/{suggestion_id}/decision",
    response_model=ResumeBuilderVersionResponse,
)
def post_resume_suggestion_decision(
    version_id: int,
    suggestion_id: str,
    payload: ResumeSuggestionDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return decide_resume_suggestion(
        db=db,
        user=current_user,
        version_id=version_id,
        suggestion_id=suggestion_id,
        decision=payload.decision,
        confirm=payload.confirm,
    )


# ==========================================
# RESUME & JD MATCHING
# ==========================================


@router.post("/jd-match", response_model=ResumeJdMatchResponse)
def post_jd_match(
    payload: ResumeJdMatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit("career_jd_match", current_user.id, 25)
    return match_resume_with_jd(db, current_user, payload)


# ==========================================
# PROJECT WORKSPACE & MILESTONE INTEGRATION
# ==========================================


@router.get("/projects/workspace", response_model=ProjectWorkspaceResponse)
def get_project_workspace(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_project_workspace(db, current_user)


@router.post("/projects/import-milestone/{milestone_id}", response_model=ProjectResponse, status_code=201)
def post_import_milestone(
    milestone_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return import_milestone_to_project(db, current_user, milestone_id)


@router.post("/projects/{project_id}/add-to-resume", response_model=ResumeBuilderVersionResponse)
def post_add_project_to_resume(
    project_id: int,
    payload: AddProjectToResumeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return add_project_to_resume_version(
        db=db,
        user=current_user,
        project_id=project_id,
        resume_version_id=payload.resume_version_id,
        confirm=payload.confirm,
    )


# ==========================================
# INTERVIEW PREPARATION STUDIO
# ==========================================


@router.get("/interview-studio", response_model=InterviewStudioResponse)
def get_interview_studio(
    category: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_interview_studio(db, current_user, category=category)


@router.post("/interview-studio/attempt", response_model=InterviewPracticeAttemptResponse, status_code=201)
def post_interview_practice_attempt(
    payload: InterviewPracticeAttemptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit("career_interview_attempt", current_user.id, 40)
    return record_interview_practice_attempt(db, current_user, payload)


# ==========================================
# COMPANY-SPECIFIC PREPARATION
# ==========================================


@router.get("/company-prep", response_model=list[CompanyPrepPlanResponse])
def get_company_prep_plans(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_company_prep_plans(db, current_user)


@router.post("/company-prep", response_model=CompanyPrepPlanResponse, status_code=201)
def post_company_prep_plan(
    payload: CompanyPrepCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit("career_company_prep", current_user.id, 25)
    return create_company_prep_plan(db, current_user, payload)


@router.delete("/company-prep/{plan_id}", status_code=204)
def remove_company_prep_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_company_prep_plan(db, current_user, plan_id)
    return Response(status_code=204)
