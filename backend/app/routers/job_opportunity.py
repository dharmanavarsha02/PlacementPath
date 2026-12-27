from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter
from app.database import get_db
from app.models.activity import Activity
from app.models.application import Application
from app.models.job_opportunity import JobOpportunity, SavedOpportunity
from app.models.roadmap_task import RoadmapTask
from app.models.skill import Skill
from app.models.user import User
from app.schemas.job_opportunity import (
    JobDiscoveryResponse,
    JobImportRequest,
    JobOpportunityResponse,
    JobSyncResponse,
    TrackApplicationResponse,
)
from app.schemas.resume_analyzer import (
    ApplyLearningTaskRequest,
    ApplyMissingSkillRequest,
)
from app.services.job_discovery_service import (
    discover_opportunities,
    import_manual_opportunity,
    score_and_serialize_opportunity,
    sync_public_job_feeds,
)


router = APIRouter(
    prefix="/jobs",
    tags=["Job & Internship Discovery"],
)

SYNC_RATE_LIMIT_MAX = 5
SYNC_RATE_LIMIT_WINDOW_SECONDS = 300


def _get_visible_opportunity(
    db: Session,
    opportunity_id: int,
    user_id: int,
) -> JobOpportunity:
    opp = db.scalar(
        select(JobOpportunity).where(
            JobOpportunity.id == opportunity_id,
            JobOpportunity.is_active.is_(True),
            or_(
                JobOpportunity.owner_user_id.is_(None),
                JobOpportunity.owner_user_id == user_id,
            ),
        )
    )
    if opp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job opportunity not found.",
        )
    return opp


@router.get("/discover", response_model=JobDiscoveryResponse)
def discover_jobs(
    q: str | None = Query(default=None, max_length=150),
    role: str | None = Query(default=None, max_length=120),
    location: str | None = Query(default=None, max_length=120),
    experience_level: str | None = Query(default=None, max_length=50),
    work_mode: str | None = Query(default=None, max_length=30),
    opportunity_type: str | None = Query(default=None, max_length=40),
    skill: str | None = Query(default=None, max_length=80),
    has_compensation: bool = Query(default=False),
    saved_only: bool = Query(default=False),
    include_expired: bool = Query(default=False),
    source: str | None = Query(default=None, max_length=100),
    graduation_year: int | None = Query(default=None, ge=2020, le=2035),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return discover_opportunities(
        db=db,
        user=current_user,
        q=q,
        role=role,
        location=location,
        experience_level=experience_level,
        work_mode=work_mode,
        opportunity_type=opportunity_type,
        skill=skill,
        has_compensation=has_compensation,
        saved_only=saved_only,
        include_expired=include_expired,
        source=source,
        graduation_year=graduation_year,
    )


@router.post("/sync", response_model=JobSyncResponse)
def sync_job_feeds(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed, retry_after = rate_limiter.check_and_record(
        bucket="jobs_feed_sync",
        user_id=current_user.id,
        max_requests=SYNC_RATE_LIMIT_MAX,
        window_seconds=SYNC_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Public feed sync rate limit reached. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    return sync_public_job_feeds(db)


@router.post(
    "/import",
    response_model=JobOpportunityResponse,
    status_code=status.HTTP_201_CREATED,
)
def import_opportunity(
    payload: JobImportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    opp, is_duplicate = import_manual_opportunity(db, current_user, payload)
    if is_duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate listing detected: you have already imported this opportunity with the same company, role, and official apply URL.",
        )

    db.add(
        Activity(
            user_id=current_user.id,
            activity_type="job-imported",
            label=f"Imported opportunity: {opp.title} at {opp.company_name}",
        )
    )
    db.commit()
    db.refresh(opp)

    return score_and_serialize_opportunity(db, current_user, opp)


@router.delete("/{opportunity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_manual_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    opp = db.scalar(
        select(JobOpportunity).where(JobOpportunity.id == opportunity_id)
    )
    if opp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job opportunity not found.",
        )
    if opp.owner_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Shared public-feed listings cannot be deleted. You can only delete your own manually imported listings.",
        )
    if opp.owner_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job opportunity not found.",
        )

    db.delete(opp)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{opportunity_id}/save", status_code=status.HTTP_201_CREATED)
def save_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    opp = _get_visible_opportunity(db, opportunity_id, current_user.id)
    existing = db.scalar(
        select(SavedOpportunity).where(
            SavedOpportunity.user_id == current_user.id,
            SavedOpportunity.opportunity_id == opp.id,
        )
    )
    if existing is not None:
        return {
            "saved": True,
            "opportunity_id": opp.id,
            "message": f'"{opp.title}" is already in your saved opportunities.',
        }

    db.add(
        SavedOpportunity(
            user_id=current_user.id,
            opportunity_id=opp.id,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()

    return {
        "saved": True,
        "opportunity_id": opp.id,
        "message": f'Saved "{opp.title}" at {opp.company_name}.',
    }


@router.delete("/{opportunity_id}/save")
def unsave_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    saved = db.scalar(
        select(SavedOpportunity).where(
            SavedOpportunity.user_id == current_user.id,
            SavedOpportunity.opportunity_id == opportunity_id,
        )
    )
    if saved is not None:
        db.delete(saved)
        db.commit()

    return {
        "saved": False,
        "opportunity_id": opportunity_id,
        "message": "Removed opportunity from saved list.",
    }


@router.post(
    "/{opportunity_id}/track-application",
    response_model=TrackApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def track_opportunity_in_applications(
    opportunity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    opp = _get_visible_opportunity(db, opportunity_id, current_user.id)
    saved = db.scalar(
        select(SavedOpportunity).where(
            SavedOpportunity.user_id == current_user.id,
            SavedOpportunity.opportunity_id == opp.id,
        )
    )

    existing_app: Application | None = None
    if saved and saved.linked_application_id:
        existing_app = db.scalar(
            select(Application).where(
                Application.id == saved.linked_application_id,
                Application.user_id == current_user.id,
            )
        )

    if existing_app is None:
        existing_app = db.scalar(
            select(Application).where(
                Application.user_id == current_user.id,
                or_(
                    Application.job_link == opp.apply_url,
                    (
                        Application.company_name.ilike(opp.company_name)
                        & Application.job_role.ilike(opp.title)
                    ),
                ),
            )
        )

    if existing_app is not None:
        if saved is None:
            saved = SavedOpportunity(
                user_id=current_user.id,
                opportunity_id=opp.id,
                linked_application_id=existing_app.id,
            )
            db.add(saved)
        else:
            saved.linked_application_id = existing_app.id
        db.commit()
        return TrackApplicationResponse(
            application_id=existing_app.id,
            already_tracked=True,
            message=f'"{opp.title}" at {opp.company_name} is already tracked in Applications.',
        )

    notes_parts = [
        f"Source: {opp.source_name}",
        f"Location: {opp.location} ({opp.work_mode})",
        f"Type: {opp.opportunity_type} · {opp.experience_level}",
    ]
    if opp.compensation_text:
        notes_parts.append(f"Compensation: {opp.compensation_text}")

    new_app = Application(
        user_id=current_user.id,
        company_name=opp.company_name[:200],
        job_role=opp.title[:200],
        application_date=date.today(),
        deadline=opp.application_deadline,
        status="Applied",
        job_link=opp.apply_url,
        notes="\n".join(notes_parts),
    )
    db.add(new_app)
    db.flush()

    if saved is None:
        db.add(
            SavedOpportunity(
                user_id=current_user.id,
                opportunity_id=opp.id,
                linked_application_id=new_app.id,
            )
        )
    else:
        saved.linked_application_id = new_app.id

    db.add(
        Activity(
            user_id=current_user.id,
            activity_type="job-tracked",
            label=f"Tracked {opp.title} at {opp.company_name} in Applications",
        )
    )
    db.commit()

    return TrackApplicationResponse(
        application_id=new_app.id,
        already_tracked=False,
        message=f'Added "{opp.title}" at {opp.company_name} to your Job Application Tracker.',
    )


@router.post("/apply-skill", status_code=status.HTTP_201_CREATED)
def apply_job_missing_skill(
    payload: ApplyMissingSkillRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill_name = payload.skill_name.strip()
    existing = db.scalar(
        select(Skill).where(
            Skill.user_id == current_user.id,
            Skill.skill_name.ilike(skill_name),
        )
    )
    if existing is not None:
        return {
            "created": False,
            "message": f'"{existing.skill_name}" is already in your Skills Tracker.',
        }

    db.add(
        Skill(
            user_id=current_user.id,
            skill_name=skill_name,
            proficiency=15,
            status="Learning",
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {
            "created": False,
            "message": f'"{skill_name}" is already in your Skills Tracker.',
        }

    return {
        "created": True,
        "message": f'Added "{skill_name}" to your Skills Tracker.',
    }


@router.post("/apply-roadmap-task", status_code=status.HTTP_201_CREATED)
def apply_job_learning_task(
    payload: ApplyLearningTaskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title = payload.title.strip()
    existing = db.scalar(
        select(RoadmapTask).where(
            RoadmapTask.user_id == current_user.id,
            RoadmapTask.title.ilike(title),
        )
    )
    if existing is not None:
        return {
            "created": False,
            "message": f'"{existing.title}" is already in your Learning Roadmap.',
        }

    db.add(
        RoadmapTask(
            user_id=current_user.id,
            title=title,
            description=(payload.description or "").strip() or None,
            week_number=payload.week_number,
            completed=False,
            due_date=None,
        )
    )
    db.commit()

    return {
        "created": True,
        "message": f'Added "{title}" to your Learning Roadmap.',
    }
