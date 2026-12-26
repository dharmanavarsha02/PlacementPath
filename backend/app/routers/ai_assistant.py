from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter
from app.database import get_db
from app.models.activity import Activity
from app.models.ai_chat import AIChatMessage, AIChatSession
from app.models.daily_task import DailyTask
from app.models.roadmap_task import RoadmapTask
from app.models.user import User
from app.schemas.ai_assistant import (
    ApplyDailyPlanRequest,
    ApplyDailyPlanResponse,
    ApplyRoadmapRequest,
    ApplyRoadmapResponse,
    AssistantOverviewResponse,
    ChatMessageResponse,
    ChatSendRequest,
    ChatSendResponse,
    ChatSessionDetailResponse,
    ChatSessionSummary,
    DailyPlanRequest,
    DailyPlanResponse,
    DynamicRoadmapRequest,
    DynamicRoadmapResponse,
    IntelligentDSARecommendationsResponse,
    SkillGapAnalysisResponse,
)
from app.services.ai_assistant_service import (
    analyze_skill_gaps,
    build_assistant_overview,
    build_student_context,
    generate_daily_study_plan,
    generate_dynamic_roadmap,
    get_intelligent_dsa_recommendations,
)
from app.services.ai_provider_service import generate_mentor_reply


router = APIRouter(
    prefix="/assistant",
    tags=["AI Placement Assistant"],
)

CHAT_RATE_LIMIT_MAX = 25
CHAT_RATE_LIMIT_WINDOW_SECONDS = 600
PLAN_RATE_LIMIT_MAX = 20
PLAN_RATE_LIMIT_WINDOW_SECONDS = 600


def _enforce_rate_limit(
    bucket: str,
    user_id: int,
    max_requests: int,
    window_seconds: int,
) -> None:
    allowed, retry_after = rate_limiter.check_and_record(
        bucket=bucket,
        user_id=user_id,
        max_requests=max_requests,
        window_seconds=window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Rate limit exceeded for AI assistant requests. "
                f"Please wait {retry_after} seconds before trying again."
            ),
            headers={"Retry-After": str(retry_after)},
        )


def _get_owned_session(
    db: Session,
    session_id: int,
    user_id: int,
) -> AIChatSession:
    session = db.scalar(
        select(AIChatSession).where(
            AIChatSession.id == session_id,
            AIChatSession.user_id == user_id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )
    return session


# ==========================================
# OVERVIEW & PERSONALIZED GUIDANCE
# ==========================================

@router.get("/overview", response_model=AssistantOverviewResponse)
def get_assistant_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = build_student_context(db, current_user)
    return build_assistant_overview(ctx)


# ==========================================
# INTELLIGENT DAILY STUDY PLANNER
# ==========================================

@router.post("/daily-plan", response_model=DailyPlanResponse)
def create_daily_study_plan(
    payload: DailyPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit(
        "assistant_plan",
        current_user.id,
        PLAN_RATE_LIMIT_MAX,
        PLAN_RATE_LIMIT_WINDOW_SECONDS,
    )
    ctx = build_student_context(db, current_user)
    return generate_daily_study_plan(
        ctx=ctx,
        available_minutes=payload.available_minutes,
        focus=payload.focus,
    )


@router.post(
    "/daily-plan/apply",
    response_model=ApplyDailyPlanResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_daily_plan_to_tasks(
    payload: ApplyDailyPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    today = date.today()
    created = 0

    for raw_title in payload.tasks:
        title = raw_title.strip()[:255]
        if not title:
            continue
        db.add(
            DailyTask(
                user_id=current_user.id,
                title=title,
                due_date=today,
                completed=False,
                completed_at=None,
            )
        )
        created += 1

    if created == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one non-empty study task is required.",
        )

    db.add(
        Activity(
            user_id=current_user.id,
            activity_type="ai-plan-applied",
            label=f"Added {created} AI study task(s) to today's plan",
        )
    )
    db.commit()

    return ApplyDailyPlanResponse(
        created_count=created,
        message=f"Added {created} task(s) to Today's Tasks on your Dashboard.",
    )


# ==========================================
# SKILL GAP ANALYSIS
# ==========================================

@router.get("/skill-gaps", response_model=SkillGapAnalysisResponse)
def get_skill_gap_analysis(
    role: str | None = Query(default=None, max_length=150),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = build_student_context(db, current_user)
    return analyze_skill_gaps(ctx, role_override=role)


# ==========================================
# DYNAMIC LEARNING ROADMAP
# ==========================================

@router.post("/roadmap/generate", response_model=DynamicRoadmapResponse)
def generate_personalized_roadmap(
    payload: DynamicRoadmapRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit(
        "assistant_roadmap",
        current_user.id,
        PLAN_RATE_LIMIT_MAX,
        PLAN_RATE_LIMIT_WINDOW_SECONDS,
    )
    ctx = build_student_context(db, current_user)
    return generate_dynamic_roadmap(
        ctx=ctx,
        duration_weeks=payload.duration_weeks,
        hours_per_day=payload.hours_per_day,
        target_role=payload.target_role,
    )


@router.post(
    "/roadmap/apply",
    response_model=ApplyRoadmapResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_roadmap_milestones(
    payload: ApplyRoadmapRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing_tasks = db.scalars(
        select(RoadmapTask).where(RoadmapTask.user_id == current_user.id)
    ).all()
    existing_titles = {t.title.strip().lower() for t in existing_tasks}

    created = 0
    skipped = 0

    for item in payload.milestones:
        title = item.title.strip()[:200]
        if not title or title.lower() in existing_titles:
            skipped += 1
            continue
        existing_titles.add(title.lower())
        db.add(
            RoadmapTask(
                user_id=current_user.id,
                title=title,
                description=item.description.strip() or None,
                week_number=max(1, item.week_number),
                completed=False,
                due_date=None,
            )
        )
        created += 1

    if created > 0:
        db.add(
            Activity(
                user_id=current_user.id,
                activity_type="ai-plan-applied",
                label=f"Saved {created} AI roadmap milestone(s)",
            )
        )
        db.commit()

    return ApplyRoadmapResponse(
        created_count=created,
        skipped_duplicates=skipped,
        message=(
            f"Saved {created} milestone(s) to your Learning Roadmap"
            + (f" ({skipped} duplicate(s) skipped)." if skipped > 0 else ".")
        ),
    )


# ==========================================
# INTELLIGENT DSA RECOMMENDATIONS (PHASE 2 REUSE)
# ==========================================

@router.get(
    "/dsa-recommendations",
    response_model=IntelligentDSARecommendationsResponse,
)
def get_dsa_recommendations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = build_student_context(db, current_user)
    return get_intelligent_dsa_recommendations(ctx)


# ==========================================
# AI MENTOR CHAT SESSIONS & MESSAGES
# ==========================================

@router.get("/chat/sessions", response_model=list[ChatSessionSummary])
def list_chat_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.execute(
        select(
            AIChatSession.id,
            AIChatSession.title,
            AIChatSession.created_at,
            AIChatSession.updated_at,
            func.count(AIChatMessage.id).label("message_count"),
        )
        .outerjoin(AIChatMessage, AIChatMessage.session_id == AIChatSession.id)
        .where(AIChatSession.user_id == current_user.id)
        .group_by(AIChatSession.id)
        .order_by(AIChatSession.updated_at.desc(), AIChatSession.id.desc())
        .limit(50)
    ).all()

    return [
        ChatSessionSummary(
            id=row.id,
            title=row.title,
            message_count=int(row.message_count),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@router.get(
    "/chat/sessions/{session_id}",
    response_model=ChatSessionDetailResponse,
)
def get_chat_session_detail(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    messages = db.scalars(
        select(AIChatMessage)
        .where(
            AIChatMessage.session_id == session.id,
            AIChatMessage.user_id == current_user.id,
        )
        .order_by(AIChatMessage.created_at.asc(), AIChatMessage.id.asc())
    ).all()

    return ChatSessionDetailResponse(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[ChatMessageResponse.model_validate(m) for m in messages],
    )


@router.post("/chat", response_model=ChatSendResponse)
def send_chat_message(
    payload: ChatSendRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_rate_limit(
        "assistant_chat",
        current_user.id,
        CHAT_RATE_LIMIT_MAX,
        CHAT_RATE_LIMIT_WINDOW_SECONDS,
    )

    cleaned_message = payload.message.strip()
    if not cleaned_message:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Message cannot be blank.",
        )

    if payload.session_id is not None:
        session = _get_owned_session(db, payload.session_id, current_user.id)
        prior_rows = db.scalars(
            select(AIChatMessage)
            .where(
                AIChatMessage.session_id == session.id,
                AIChatMessage.user_id == current_user.id,
            )
            .order_by(AIChatMessage.created_at.asc(), AIChatMessage.id.asc())
        ).all()
        history = [{"role": m.role, "content": m.content} for m in prior_rows]
    else:
        title_seed = cleaned_message.splitlines()[0].strip()
        session_title = (title_seed[:72] + "...") if len(title_seed) > 75 else title_seed
        session = AIChatSession(
            user_id=current_user.id,
            title=session_title or "Placement Prep Session",
        )
        db.add(session)
        db.flush()
        history = []

    ctx = build_student_context(db, current_user)
    gap_report = analyze_skill_gaps(ctx)
    missing_skills = [
        s.skill_name for s in gap_report.skills if s.status in ("Missing", "Needs Improvement")
    ]
    top_recs = [
        f"{r.title} ({r.topic}, {r.difficulty})" for r in ctx.dsa.recommendations[:5]
    ]

    generation = generate_mentor_reply(
        user_message=cleaned_message,
        history=history,
        snapshot=ctx.snapshot,
        missing_skills=missing_skills,
        top_recommendations=top_recs,
    )

    now = datetime.now(timezone.utc)
    user_msg = AIChatMessage(
        session_id=session.id,
        user_id=current_user.id,
        role="user",
        content=cleaned_message,
        provider=None,
        model_name=None,
    )
    assistant_msg = AIChatMessage(
        session_id=session.id,
        user_id=current_user.id,
        role="assistant",
        content=generation.content,
        provider=generation.provider,
        model_name=generation.model_name,
    )
    session.updated_at = now

    db.add_all([user_msg, assistant_msg])
    db.commit()
    db.refresh(session)
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatSendResponse(
        session_id=session.id,
        session_title=session.title,
        user_message=ChatMessageResponse.model_validate(user_msg),
        assistant_message=ChatMessageResponse.model_validate(assistant_msg),
        fallback_used=generation.fallback_used,
        provider_note=generation.note,
    )


@router.delete(
    "/chat/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    db.delete(session)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
