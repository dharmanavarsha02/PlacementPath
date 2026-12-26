from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter
from app.database import get_db
from app.models.activity import Activity
from app.models.mock_interview import MockInterviewAnswer, MockInterviewSession
from app.models.user import User
from app.schemas.mock_interview import (
    InterviewAnalyticsResponse,
    InterviewCatalogQuestionResponse,
    MockAnswerSubmitRequest,
    MockInterviewSessionResponse,
    MockInterviewSessionSummary,
    MockSessionCreateRequest,
)
from app.services.ai_assistant_service import resolve_role_key
from app.services.interview_prep_service import (
    QUESTION_BY_KEY,
    build_interview_analytics,
    evaluate_interview_answer,
    finalize_session_summary,
    list_catalog_questions,
    select_questions_for_session,
    serialize_session,
)


router = APIRouter(
    prefix="/interviews/ai",
    tags=["AI Interview Preparation"],
)

SESSION_RATE_LIMIT_MAX = 15
ANSWER_RATE_LIMIT_MAX = 40
RATE_LIMIT_WINDOW_SECONDS = 600


def _enforce_limit(bucket: str, user_id: int, max_requests: int) -> None:
    allowed, retry_after = rate_limiter.check_and_record(
        bucket=bucket,
        user_id=user_id,
        max_requests=max_requests,
        window_seconds=RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Wait {retry_after} seconds before trying again.",
            headers={"Retry-After": str(retry_after)},
        )


def _get_owned_session(
    db: Session,
    session_id: int,
    user_id: int,
) -> MockInterviewSession:
    session = db.scalar(
        select(MockInterviewSession)
        .options(selectinload(MockInterviewSession.answers))
        .where(
            MockInterviewSession.id == session_id,
            MockInterviewSession.user_id == user_id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock interview session not found.",
        )
    return session


# ==========================================
# ANALYTICS & QUESTION CATALOG
# ==========================================

@router.get("/analytics", response_model=InterviewAnalyticsResponse)
def get_interview_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_interview_analytics(db=db, user=current_user)


@router.get("/catalog", response_model=list[InterviewCatalogQuestionResponse])
def get_question_catalog(
    category: str | None = Query(default=None, max_length=80),
    current_user: User = Depends(get_current_user),
):
    return list_catalog_questions(category=category)


# ==========================================
# MOCK INTERVIEW SESSIONS
# ==========================================

@router.post(
    "/sessions",
    response_model=MockInterviewSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_mock_session(
    payload: MockSessionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_limit("mock_interview_start", current_user.id, SESSION_RATE_LIMIT_MAX)

    recent_keys = set(
        db.scalars(
            select(MockInterviewAnswer.question_key)
            .where(MockInterviewAnswer.user_id == current_user.id)
            .order_by(MockInterviewAnswer.id.desc())
            .limit(20)
        ).all()
    )

    resolved_role = resolve_role_key(payload.target_role or current_user.target_role)
    selected = select_questions_for_session(
        target_role=resolved_role,
        category=payload.category,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        recently_seen_keys=recent_keys,
    )

    if not selected:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No interview questions available for the chosen filters.",
        )

    session = MockInterviewSession(
        user_id=current_user.id,
        target_role=resolved_role,
        category=payload.category,
        difficulty=payload.difficulty,
        status="in_progress",
        total_questions=len(selected),
        answered_questions=0,
        strengths=[],
        improvement_areas=[],
        evaluation_provider="deterministic_fallback",
    )
    db.add(session)
    db.flush()

    for order_idx, template in enumerate(selected, start=1):
        db.add(
            MockInterviewAnswer(
                session_id=session.id,
                user_id=current_user.id,
                question_order=order_idx,
                question_key=template.key,
                category=template.category,
                difficulty=template.difficulty,
                question_text=template.question,
                expected_concepts=[c.label for c in template.concepts],
                reference_answer=template.reference_answer,
                matched_concepts=[],
                missed_concepts=[],
                improvement_tips=[],
            )
        )

    db.commit()
    loaded = _get_owned_session(db, session.id, current_user.id)
    return serialize_session(loaded)


@router.get("/sessions", response_model=list[MockInterviewSessionSummary])
def list_mock_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = db.scalars(
        select(MockInterviewSession)
        .where(MockInterviewSession.user_id == current_user.id)
        .order_by(MockInterviewSession.started_at.desc(), MockInterviewSession.id.desc())
        .limit(30)
    ).all()

    return [
        MockInterviewSessionSummary(
            id=s.id,
            target_role=s.target_role,
            category=s.category,
            difficulty=s.difficulty,
            status=s.status,
            total_questions=s.total_questions,
            answered_questions=s.answered_questions,
            average_score=s.average_score,
            started_at=s.started_at,
            completed_at=s.completed_at,
        )
        for s in sessions
    ]


@router.get("/sessions/{session_id}", response_model=MockInterviewSessionResponse)
def get_mock_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    return serialize_session(session)


@router.post(
    "/sessions/{session_id}/answers/{answer_id}",
    response_model=MockInterviewSessionResponse,
)
def submit_mock_answer(
    session_id: int,
    answer_id: int,
    payload: MockAnswerSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _enforce_limit("mock_interview_answer", current_user.id, ANSWER_RATE_LIMIT_MAX)

    session = _get_owned_session(db, session_id, current_user.id)
    answer = next((a for a in session.answers if a.id == answer_id), None)
    if answer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview question not found in this session.",
        )

    cleaned = payload.user_answer.strip()
    if len(cleaned) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please provide a response of at least 5 characters.",
        )

    template = QUESTION_BY_KEY.get(answer.question_key)
    if template is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Question evaluation rubric is unavailable.",
        )

    eval_result = evaluate_interview_answer(template, cleaned)

    answer.user_answer = cleaned
    answer.score = int(eval_result["score"])
    answer.concept_coverage_score = int(eval_result["concept_coverage_score"])
    answer.clarity_structure_score = int(eval_result["clarity_structure_score"])
    answer.depth_examples_score = int(eval_result["depth_examples_score"])
    answer.matched_concepts = list(eval_result["matched_concepts"])
    answer.missed_concepts = list(eval_result["missed_concepts"])
    answer.feedback = str(eval_result["feedback"])
    answer.improvement_tips = list(eval_result["improvement_tips"])
    answer.evaluation_provider = str(eval_result["evaluation_provider"])
    answer.answered_at = datetime.now(timezone.utc)

    answered_count = sum(1 for a in session.answers if a.score is not None)
    session.answered_questions = answered_count
    session.evaluation_provider = str(eval_result["evaluation_provider"])

    if answered_count >= session.total_questions and session.status != "completed":
        finalize_session_summary(session)
        db.add(
            Activity(
                user_id=current_user.id,
                activity_type="interview-question-completed",
                label=(
                    f"Completed {session.category} mock interview "
                    f"(avg {session.average_score}/100)"
                ),
            )
        )
    elif answered_count > 0:
        session.average_score = round(
            sum(a.score or 0 for a in session.answers if a.score is not None)
            / answered_count
        )

    db.commit()
    refreshed = _get_owned_session(db, session.id, current_user.id)
    return serialize_session(refreshed)


@router.post(
    "/sessions/{session_id}/complete",
    response_model=MockInterviewSessionResponse,
)
def complete_mock_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    if session.status != "completed":
        finalize_session_summary(session)
        if session.answered_questions > 0:
            db.add(
                Activity(
                    user_id=current_user.id,
                    activity_type="interview-question-completed",
                    label=(
                        f"Completed {session.category} mock interview "
                        f"(avg {session.average_score}/100)"
                    ),
                )
            )
        db.commit()

    refreshed = _get_owned_session(db, session.id, current_user.id)
    return serialize_session(refreshed)


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_mock_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user.id)
    db.delete(session)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
