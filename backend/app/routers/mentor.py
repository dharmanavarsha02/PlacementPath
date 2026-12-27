from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter
from app.data.preparation_curriculum import DSA_TOPICS
from app.database import get_db
from app.models.user import User
from app.schemas.mentor import (
    DSAGuidanceRequest,
    DSAGuidanceResponse,
    IntelligentDailyPlanRequest,
    IntelligentDailyPlanResponse,
    MentorChatSendRequest,
    MentorChatSendResponse,
    MentorChatSessionDetail,
    MentorChatSessionSummary,
    MentorIntelligenceOverviewResponse,
    MentorPreferencesUpdateRequest,
    WeeklyReviewResponse,
)
from app.services.mentor_intelligence_service import (
    build_weekly_performance_review,
    delete_mentor_chat_session,
    generate_intelligent_daily_plan,
    get_guided_dsa_assistance,
    get_mentor_chat_session,
    get_mentor_intelligence_overview,
    list_mentor_chat_sessions,
    send_mentor_chat_message,
    update_mentor_preferences,
)

router = APIRouter(
    prefix="/mentor",
    tags=["AI Mentor & Central Intelligence (2.0 Phase 5)"],
)

MENTOR_CHAT_LIMIT = 30
MENTOR_PLAN_LIMIT = 25
MENTOR_GUIDANCE_LIMIT = 40
MENTOR_WINDOW_SECONDS = 600


def _check_limit(bucket: str, user_id: int, limit: int) -> None:
    allowed, retry_after = rate_limiter.check_and_record(
        bucket=bucket,
        user_id=user_id,
        max_requests=limit,
        window_seconds=MENTOR_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for AI Mentor requests. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )


@router.get("/intelligence", response_model=MentorIntelligenceOverviewResponse)
def read_mentor_intelligence(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_mentor_intelligence_overview(db, current_user)


@router.put("/preferences", response_model=MentorIntelligenceOverviewResponse)
def save_mentor_preferences(
    payload: MentorPreferencesUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_mentor_preferences(db, current_user, payload)


@router.post("/daily-plan", response_model=IntelligentDailyPlanResponse)
def build_intelligent_plan(
    payload: IntelligentDailyPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_limit("mentor_daily_plan", current_user.id, MENTOR_PLAN_LIMIT)
    return generate_intelligent_daily_plan(db, current_user, payload)


@router.get("/chat/sessions", response_model=list[MentorChatSessionSummary])
def read_chat_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_mentor_chat_sessions(db, current_user)


@router.get("/chat/sessions/{session_id}", response_model=MentorChatSessionDetail)
def read_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_mentor_chat_session(db, current_user, session_id)


@router.post("/chat", response_model=MentorChatSendResponse)
def post_mentor_chat(
    payload: MentorChatSendRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_limit("mentor_chat", current_user.id, MENTOR_CHAT_LIMIT)
    return send_mentor_chat_message(db, current_user, payload)


@router.delete("/chat/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_mentor_chat_session(db, current_user, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/dsa-problems")
def list_curated_dsa_problems_for_guidance(
    current_user: User = Depends(get_current_user),
):
    """Returns curated DSA problem options for the 6-stage Guided DSA Coach."""
    _ = current_user
    return [
        {
            "problem_key": p.problem_key,
            "title": p.title,
            "topic_name": p.topic_name,
            "difficulty": p.difficulty,
            "platform": p.platform,
            "url": p.url,
        }
        for topic in DSA_TOPICS
        for p in topic.problems
    ]


@router.post("/dsa-guidance", response_model=DSAGuidanceResponse)
def request_guided_dsa_assistance(
    payload: DSAGuidanceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_limit("mentor_dsa_guidance", current_user.id, MENTOR_GUIDANCE_LIMIT)
    return get_guided_dsa_assistance(db, current_user, payload)


@router.get("/weekly-review", response_model=WeeklyReviewResponse)
def read_weekly_review(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_weekly_performance_review(db, current_user)
