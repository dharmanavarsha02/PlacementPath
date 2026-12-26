from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.activity import Activity
from app.models.user import User
from app.schemas.readiness import (
    PlacementReadinessResponse,
    ReadinessHistoryPoint,
)
from app.services.readiness_service import compute_placement_readiness


router = APIRouter(
    prefix="/readiness",
    tags=["Placement Readiness Dashboard"],
)


@router.get("/overview", response_model=PlacementReadinessResponse)
def get_placement_readiness_overview(
    role: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return compute_placement_readiness(
        db=db,
        user=current_user,
        role_override=role.strip() if role and role.strip() else None,
        persist_snapshot=True,
    )


@router.post(
    "/snapshot",
    response_model=ReadinessHistoryPoint,
    status_code=status.HTTP_201_CREATED,
)
def record_readiness_snapshot(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    overview = compute_placement_readiness(
        db=db,
        user=current_user,
        role_override=None,
        persist_snapshot=True,
    )
    db.add(
        Activity(
            user_id=current_user.id,
            activity_type="readiness-snapshot",
            label=(
                f"Recorded Placement Readiness snapshot: {overview.overall_score}/100 "
                f"({overview.readiness_band})"
            ),
        )
    )
    db.commit()
    return overview.history[-1]
