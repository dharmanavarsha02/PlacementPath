from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter
from app.database import get_db
from app.models.activity import Activity
from app.models.portfolio import Portfolio
from app.models.resume_analysis import ResumeAnalysis
from app.models.roadmap_task import RoadmapTask
from app.models.skill import Skill
from app.models.user import User
from app.routers.portfolio import UPLOAD_DIR
from app.schemas.resume_analyzer import (
    ApplyLearningTaskRequest,
    ApplyMissingSkillRequest,
    ResumeAnalysisHistoryItem,
    ResumeAnalysisResponse,
    ResumeAnalyzeRequest,
    ResumeAnalyzerStatusResponse,
    ResumeVersionComparisonResponse,
)
from app.services.ai_assistant_service import ROLE_SKILL_BENCHMARKS, resolve_role_key
from app.services.resume_analyzer_service import (
    ResumeExtractionError,
    compare_resume_versions,
    run_resume_analysis,
    serialize_history_item,
    serialize_resume_analysis,
)


router = APIRouter(
    prefix="/resume-analyzer",
    tags=["Smart Resume Analyzer"],
)

ANALYZE_RATE_LIMIT_MAX = 15
ANALYZE_RATE_LIMIT_WINDOW_SECONDS = 600


def _get_user_tracker_sets(db: Session, user_id: int) -> tuple[set[str], set[str]]:
    skills_lower = {
        s.skill_name.strip().lower()
        for s in db.scalars(select(Skill).where(Skill.user_id == user_id)).all()
    }
    roadmap_lower = {
        t.title.strip().lower()
        for t in db.scalars(select(RoadmapTask).where(RoadmapTask.user_id == user_id)).all()
    }
    return skills_lower, roadmap_lower


def _get_owned_analysis(
    db: Session,
    analysis_id: int,
    user_id: int,
) -> ResumeAnalysis:
    record = db.scalar(
        select(ResumeAnalysis).where(
            ResumeAnalysis.id == analysis_id,
            ResumeAnalysis.user_id == user_id,
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume analysis not found.",
        )
    return record


# ==========================================
# STATUS, LATEST ANALYSIS & HISTORY
# ==========================================

@router.get("/status", response_model=ResumeAnalyzerStatusResponse)
def get_analyzer_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    portfolio = db.scalar(
        select(Portfolio).where(Portfolio.user_id == current_user.id)
    )
    has_resume = bool(portfolio and portfolio.resume_name and portfolio.resume_path)

    analyses = db.scalars(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.user_id == current_user.id)
        .order_by(ResumeAnalysis.version_number.desc(), ResumeAnalysis.id.desc())
        .limit(30)
    ).all()

    skills_lower, roadmap_lower = _get_user_tracker_sets(db, current_user.id)

    latest = (
        serialize_resume_analysis(analyses[0], skills_lower, roadmap_lower)
        if analyses
        else None
    )

    return ResumeAnalyzerStatusResponse(
        has_uploaded_resume=has_resume,
        resume_name=portfolio.resume_name if has_resume else None,
        default_target_role=resolve_role_key(current_user.target_role),
        available_roles=list(ROLE_SKILL_BENCHMARKS.keys()),
        analyses_count=len(analyses),
        latest_analysis=latest,
        history=[serialize_history_item(item) for item in analyses],
    )


# ==========================================
# RUN RESUME ANALYSIS ON UPLOADED PDF
# ==========================================

@router.post(
    "/analyze",
    response_model=ResumeAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def analyze_uploaded_resume(
    payload: ResumeAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed, retry_after = rate_limiter.check_and_record(
        bucket="resume_analyze",
        user_id=current_user.id,
        max_requests=ANALYZE_RATE_LIMIT_MAX,
        window_seconds=ANALYZE_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many resume analyses requested. Wait {retry_after} seconds and try again.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        record = run_resume_analysis(
            db=db,
            user=current_user,
            upload_dir=UPLOAD_DIR,
            target_role=payload.target_role,
            job_title=payload.job_title,
            job_description=payload.job_description,
        )
    except ResumeExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    db.add(
        Activity(
            user_id=current_user.id,
            activity_type="resume-analyzed",
            label=(
                f"Analyzed resume v{record.version_number} for {record.target_role} "
                f"(score {record.overall_score}/100)"
            ),
        )
    )
    db.commit()
    db.refresh(record)

    skills_lower, roadmap_lower = _get_user_tracker_sets(db, current_user.id)
    return serialize_resume_analysis(record, skills_lower, roadmap_lower)


# ==========================================
# COMPARE TWO SAVED RESUME VERSIONS
# ==========================================

@router.get("/compare", response_model=ResumeVersionComparisonResponse)
def compare_versions(
    base_id: int = Query(ge=1),
    target_id: int = Query(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if base_id == target_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Select two different resume versions to compare.",
        )

    base = _get_owned_analysis(db, base_id, current_user.id)
    target = _get_owned_analysis(db, target_id, current_user.id)
    return compare_resume_versions(base, target)


# ==========================================
# LIST / GET / DELETE ANALYSIS HISTORY
# ==========================================

@router.get("/history", response_model=list[ResumeAnalysisHistoryItem])
def get_analysis_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    analyses = db.scalars(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.user_id == current_user.id)
        .order_by(ResumeAnalysis.version_number.desc(), ResumeAnalysis.id.desc())
        .limit(50)
    ).all()
    return [serialize_history_item(item) for item in analyses]


@router.get("/{analysis_id}", response_model=ResumeAnalysisResponse)
def get_analysis_detail(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = _get_owned_analysis(db, analysis_id, current_user.id)
    skills_lower, roadmap_lower = _get_user_tracker_sets(db, current_user.id)
    return serialize_resume_analysis(record, skills_lower, roadmap_lower)


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = _get_owned_analysis(db, analysis_id, current_user.id)
    db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==========================================
# INTEGRATE RECOMMENDATIONS WITH SKILLS & ROADMAP
# ==========================================

@router.post("/apply-skill", status_code=status.HTTP_201_CREATED)
def apply_missing_skill_to_tracker(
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

    new_skill = Skill(
        user_id=current_user.id,
        skill_name=skill_name,
        proficiency=15,
        status="Learning",
    )
    db.add(new_skill)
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
def apply_learning_task_to_roadmap(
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
