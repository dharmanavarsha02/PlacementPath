from fastapi import (
    APIRouter,
    Depends,
    Response,
    HTTPException,
)

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.interview_progress import InterviewProgress

from app.schemas.interview import (
    InterviewProgressCreate,
    InterviewProgressResponse,
)


router = APIRouter(
    prefix="/interviews",
    tags=["Mock Interviews"],
)


# GET COMPLETED QUESTIONS

@router.get(
    "/progress",
    response_model=list[InterviewProgressResponse],
)
def get_interview_progress(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    statement = select(InterviewProgress).where(
        InterviewProgress.user_id == current_user.id
    )

    return db.scalars(statement).all()


# MARK QUESTION AS COMPLETED

@router.post(
    "/progress",
    response_model=InterviewProgressResponse,
    status_code=201,
)
def complete_question(
    payload: InterviewProgressCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    question_id = payload.question_id.strip()

    if not question_id:
        raise HTTPException(
            status_code=422,
            detail="Question ID cannot be blank.",
        )

    statement = select(InterviewProgress).where(
        InterviewProgress.user_id == current_user.id,
        InterviewProgress.question_id == question_id,
    )

    existing = db.scalar(statement)

    if existing:
        return existing

    progress = InterviewProgress(
        user_id=current_user.id,
        question_id=question_id,
    )

    db.add(progress)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        existing = db.scalar(statement)

        if existing:
            return existing

        raise

    db.refresh(progress)

    return progress


# MARK QUESTION AS INCOMPLETE

@router.delete(
    "/progress/{question_id}",
    status_code=204,
)
def remove_question_progress(
    question_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    statement = select(InterviewProgress).where(
        InterviewProgress.user_id == current_user.id,
        InterviewProgress.question_id == question_id,
    )

    progress = db.scalar(statement)

    if progress:
        db.delete(progress)
        db.commit()

    return Response(status_code=204)