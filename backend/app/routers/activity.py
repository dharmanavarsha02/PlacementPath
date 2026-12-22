from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User
from app.models.activity import Activity

from app.schemas.activity import (
    ActivityCreate,
    ActivityResponse,
)


router = APIRouter(
    prefix="/activities",
    tags=["Activity History"]
)


# ==========================================
# GET ALL USER ACTIVITIES
# ==========================================

@router.get(
    "",
    response_model=list[ActivityResponse]
)
def get_activities(
    limit: int = Query(default=2000, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    statement = (
        select(Activity)
        .where(
            Activity.user_id == current_user.id
        )
        .order_by(
            Activity.created_at.desc(),
            Activity.id.desc()
        )
        .offset(offset)
        .limit(limit)
    )

    activities = db.scalars(statement).all()

    return activities


# ==========================================
# GET SINGLE ACTIVITY
# ==========================================

@router.get(
    "/{activity_id}",
    response_model=ActivityResponse
)
def get_activity(
    activity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    activity = db.scalar(
        select(Activity).where(
            Activity.id == activity_id,
            Activity.user_id == current_user.id
        )
    )

    if activity is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Activity not found."
        )

    return activity


# ==========================================
# CREATE ACTIVITY
# ==========================================

@router.post(
    "",
    response_model=ActivityResponse,
    status_code=status.HTTP_201_CREATED
)
def create_activity(
    payload: ActivityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    label = payload.label.strip()

    if not label:

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Activity label cannot be empty."
        )

    activity = Activity(
        user_id=current_user.id,
        activity_type=payload.activity_type,
        label=label
    )

    db.add(activity)

    db.commit()

    db.refresh(activity)

    return activity