from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.activity import Activity
from app.models.dsa_problem import DSAProblem
from app.models.user import User
from app.models.user_settings import UserSettings
from app.schemas.dsa_analytics import (
    DSAAnalyticsOverview,
    DSATargetResponse,
    DSATargetUpdate,
    RevisionLogRequest,
    RevisionLogResponse,
)
from app.services.dsa_analytics_service import (
    build_dsa_analytics,
    compute_next_revision_interval_days,
    get_or_create_dsa_target,
)


router = APIRouter(
    prefix="/dsa/analytics",
    tags=["DSA Analytics"],
)


# ==========================================
# GET INTELLIGENT DSA ANALYTICS OVERVIEW
# ==========================================

@router.get("/overview", response_model=DSAAnalyticsOverview)
def get_dsa_analytics_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_dsa_analytics(db=db, user_id=current_user.id)


# ==========================================
# GET STUDENT-DEFINED DSA TARGETS
# ==========================================

@router.get("/targets", response_model=DSATargetResponse)
def get_dsa_targets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target = get_or_create_dsa_target(db, current_user.id)
    return DSATargetResponse.model_validate(target)


# ==========================================
# UPDATE STUDENT-DEFINED DSA TARGETS
# ==========================================

@router.put("/targets", response_model=DSATargetResponse)
def update_dsa_targets(
    payload: DSATargetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target = get_or_create_dsa_target(db, current_user.id)

    target.daily_target = payload.daily_target
    target.weekly_target = payload.weekly_target
    target.monthly_target = payload.monthly_target
    target.total_target = payload.total_target
    target.target_easy_pct = payload.target_easy_pct
    target.target_medium_pct = payload.target_medium_pct
    target.target_hard_pct = payload.target_hard_pct

    # Keep UserSettings.daily_dsa_goal aligned if settings record exists
    settings = db.scalar(
        select(UserSettings).where(UserSettings.user_id == current_user.id)
    )
    if settings is not None:
        settings.daily_dsa_goal = payload.daily_target

    db.commit()
    db.refresh(target)
    return DSATargetResponse.model_validate(target)


# ==========================================
# LOG SPACED REPETITION REVISION
# ==========================================

@router.post("/revisions/{problem_id}", response_model=RevisionLogResponse)
def log_dsa_revision(
    problem_id: int,
    payload: RevisionLogRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    problem = db.scalar(
        select(DSAProblem).where(
            DSAProblem.id == problem_id,
            DSAProblem.user_id == current_user.id,
        )
    )

    if problem is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="DSA problem not found.",
        )

    now = datetime.now(timezone.utc)
    interval_days = compute_next_revision_interval_days(
        current_revision_count=problem.revision_count,
        confidence=payload.confidence,
        difficulty=problem.difficulty,
    )

    problem.last_revised_at = now
    problem.next_revision_at = now + timedelta(days=interval_days)
    problem.confidence_level = payload.confidence

    if payload.confidence <= 2:
        problem.status = "Revision"
        problem.revision_count = max(0, problem.revision_count)
    else:
        problem.revision_count += 1
        if problem.status == "Revision" and payload.confidence >= 4:
            problem.status = "Solved"

    if payload.notes is not None and payload.notes.strip():
        cleaned_note = payload.notes.strip()
        problem.notes = (
            f"{problem.notes}\n\n[Revision {now.date().isoformat()}] {cleaned_note}"
            if problem.notes
            else cleaned_note
        )

    db.add(
        Activity(
            user_id=current_user.id,
            activity_type="dsa-revision-completed",
            label=f"Revised {problem.title} (confidence {payload.confidence}/5, next in {interval_days}d)",
        )
    )

    db.commit()
    db.refresh(problem)

    return RevisionLogResponse(
        problem_id=problem.id,
        title=problem.title,
        status=problem.status,
        revision_count=problem.revision_count,
        confidence_level=problem.confidence_level or payload.confidence,
        last_revised_at=problem.last_revised_at,
        next_revision_at=problem.next_revision_at,
        interval_days=interval_days,
        message=f"Revision logged. Next review scheduled in {interval_days} day(s).",
    )
