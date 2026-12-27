from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.activity import Activity
from app.models.daily_task import DailyTask
from app.models.dsa_problem import DSAProblem
from app.models.preparation import TopicResourceProgress
from app.models.user import User
from app.data.preparation_curriculum import RESOURCES_BY_KEY
from app.schemas.onboarding import (
    ActionableDailyTaskResponse,
    CustomDailyTaskCreateRequest,
    DailyTaskActionRequest,
    OnboardingCompleteResponse,
    OnboardingProfileResponse,
    OnboardingProfileUpdateRequest,
    PlanCustomizeRequest,
    TodayCommandCentreResponse,
)
from app.services.onboarding_dashboard_service import (
    _sanitize_tracks,
    _serialize_daily_task,
    build_today_command_centre,
    complete_onboarding,
    generate_today_plan,
    get_or_create_student_profile,
    serialize_onboarding_profile,
    update_onboarding_profile,
)


router = APIRouter(
    tags=["Student Onboarding & Daily Command Centre"],
)


# ==========================================
# STUDENT ONBOARDING ENDPOINTS
# ==========================================

@router.get("/onboarding/profile", response_model=OnboardingProfileResponse)
def get_onboarding_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return serialize_onboarding_profile(db, current_user)


@router.put("/onboarding/profile", response_model=OnboardingProfileResponse)
def save_onboarding_profile(
    payload: OnboardingProfileUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_onboarding_profile(db, current_user, payload)


@router.post("/onboarding/complete", response_model=OnboardingCompleteResponse)
def finish_onboarding(
    payload: OnboardingProfileUpdateRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return complete_onboarding(db, current_user, payload)


# ==========================================
# ACTION-ORIENTED DASHBOARD ENDPOINTS
# ==========================================

@router.get("/dashboard/today", response_model=TodayCommandCentreResponse)
def get_dashboard_today(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_today_command_centre(db, current_user)


@router.post("/dashboard/today/generate", response_model=TodayCommandCentreResponse)
def regenerate_today_plan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    generate_today_plan(db, current_user, replace_pending=True)
    db.commit()
    return build_today_command_centre(db, current_user)


@router.put("/dashboard/today/customize", response_model=TodayCommandCentreResponse)
def customize_daily_plan_preferences(
    payload: PlanCustomizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = get_or_create_student_profile(db, current_user)
    profile.daily_study_minutes = payload.daily_study_minutes
    profile.enabled_tracks = _sanitize_tracks(payload.enabled_tracks)
    db.flush()

    if payload.regenerate_today:
        generate_today_plan(db, current_user, replace_pending=True)

    db.commit()
    return build_today_command_centre(db, current_user)


@router.post(
    "/dashboard/tasks",
    response_model=ActionableDailyTaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_custom_actionable_task(
    payload: CustomDailyTaskCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = DailyTask(
        user_id=current_user.id,
        title=payload.title,
        due_date=payload.due_date or date.today(),
        completed=False,
        category=payload.category,
        track_slug=payload.track_slug,
        topic=payload.topic,
        difficulty=payload.difficulty,
        estimated_minutes=payload.estimated_minutes,
        platform=payload.platform,
        resource_url=str(payload.resource_url) if payload.resource_url else None,
        status="pending",
        ai_generated=False,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return _serialize_daily_task(task)


@router.patch("/dashboard/tasks/{task_id}/action", response_model=ActionableDailyTaskResponse)
def perform_daily_task_action(
    task_id: int,
    payload: DailyTaskActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = db.scalar(
        select(DailyTask).where(
            DailyTask.id == task_id,
            DailyTask.user_id == current_user.id,
        )
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Daily preparation task not found.",
        )

    now = datetime.now(timezone.utc)

    if payload.action == "complete":
        was_completed = task.completed
        task.status = "completed"
        task.completed = True
        task.completed_at = now

        if not was_completed:
            db.add(
                Activity(
                    user_id=current_user.id,
                    activity_type="task-completed",
                    label=f"Completed {task.title} ({task.category})",
                )
            )
            # If tied to a tracked DSA revision problem, sync revision timestamp cleanly
            if task.source_problem_id is not None:
                prob = db.scalar(
                    select(DSAProblem).where(
                        DSAProblem.id == task.source_problem_id,
                        DSAProblem.user_id == current_user.id,
                    )
                )
                if prob is not None:
                    prob.revision_count = (prob.revision_count or 0) + 1
                    prob.last_revised_at = now
                    prob.next_revision_at = now + timedelta(days=7)

            # Bi-directional sync: if task URL matches a curriculum resource, mark it complete in My Preparation
            if task.resource_url:
                norm_url = task.resource_url.strip().rstrip("/").lower()
                for res_key, (topic, res) in RESOURCES_BY_KEY.items():
                    if res.url and res.url.strip().rstrip("/").lower() == norm_url:
                        existing_res = db.scalar(
                            select(TopicResourceProgress).where(
                                TopicResourceProgress.user_id == current_user.id,
                                TopicResourceProgress.track_slug == topic.track_slug,
                                TopicResourceProgress.topic_slug == topic.slug,
                                TopicResourceProgress.resource_key == res_key,
                            )
                        )
                        if existing_res is None:
                            db.add(
                                TopicResourceProgress(
                                    user_id=current_user.id,
                                    track_slug=topic.track_slug,
                                    topic_slug=topic.slug,
                                    resource_key=res_key,
                                    resource_type=res.resource_type,
                                    completed=True,
                                    completed_at=now,
                                    next_revision_at=now + timedelta(days=14),
                                )
                            )
                        else:
                            existing_res.completed = True
                            existing_res.completed_at = now
                        break

    elif payload.action == "undo":
        task.status = "pending"
        task.completed = False
        task.completed_at = None

    elif payload.action == "skip":
        task.status = "skipped"
        task.completed = False
        task.completed_at = None

    elif payload.action == "reschedule":
        target_date = payload.reschedule_date or (date.today() + timedelta(days=1))
        if target_date <= date.today():
            target_date = date.today() + timedelta(days=1)
        task.due_date = target_date
        task.status = "pending"
        task.completed = False
        task.completed_at = None

    db.commit()
    db.refresh(task)
    return _serialize_daily_task(task)
