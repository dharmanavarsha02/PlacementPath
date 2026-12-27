from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.preparation import (
    CodingAttemptRecordResponse,
    CommunicationSessionCreateRequest,
    CommunicationSessionResponse,
    DevelopmentMilestoneCreateRequest,
    DevelopmentMilestoneResponse,
    DevelopmentMilestoneUpdateRequest,
    MentorPreparationContextResponse,
    PreparationOverviewResponse,
    RecordCodingAttemptRequest,
    RecordCodingAttemptResponse,
    ToggleResourceRequest,
    ToggleResourceResponse,
    TrackDetailResponse,
    TrackFocusUpdateRequest,
    TrackPreferencesUpdateRequest,
    UnifiedProgressResponse,
)
from app.services.preparation_service import (
    build_mentor_preparation_context,
    build_unified_progress,
    create_communication_session,
    create_development_milestone,
    delete_development_milestone,
    get_preparation_overview,
    get_problem_attempt_history,
    get_track_detail,
    record_coding_attempt,
    toggle_topic_resource,
    update_development_milestone,
    update_enabled_tracks,
    update_track_focus,
)

router = APIRouter(tags=["Unified Preparation & Progress (2.0 Phase 4)"])


@router.get("/preparation/overview", response_model=PreparationOverviewResponse)
def read_preparation_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_preparation_overview(db, current_user)


@router.put("/preparation/tracks/preferences", response_model=PreparationOverviewResponse)
def save_enabled_tracks(
    payload: TrackPreferencesUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_enabled_tracks(db, current_user, payload.enabled_tracks)


@router.get("/preparation/tracks/{track_slug}", response_model=TrackDetailResponse)
def read_track_detail(
    track_slug: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_track_detail(db, current_user, track_slug)


@router.put("/preparation/tracks/{track_slug}/focus", response_model=TrackDetailResponse)
def save_track_focus(
    track_slug: str,
    payload: TrackFocusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_track_focus(db, current_user, track_slug, payload)


@router.post("/preparation/resources/toggle", response_model=ToggleResourceResponse)
def toggle_curriculum_resource(
    payload: ToggleResourceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return toggle_topic_resource(db, current_user, payload)


@router.post(
    "/preparation/attempts",
    response_model=RecordCodingAttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
def log_coding_attempt(
    payload: RecordCodingAttemptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return record_coding_attempt(db, current_user, payload)


@router.get(
    "/preparation/attempts/{problem_key}",
    response_model=list[CodingAttemptRecordResponse],
)
def list_problem_attempts(
    problem_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_problem_attempt_history(db, current_user, problem_key)


@router.post(
    "/preparation/development/milestones",
    response_model=DevelopmentMilestoneResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_dev_milestone(
    payload: DevelopmentMilestoneCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_development_milestone(db, current_user, payload)


@router.patch(
    "/preparation/development/milestones/{milestone_id}",
    response_model=DevelopmentMilestoneResponse,
)
def edit_dev_milestone(
    milestone_id: int,
    payload: DevelopmentMilestoneUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_development_milestone(db, current_user, milestone_id, payload)


@router.delete(
    "/preparation/development/milestones/{milestone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_dev_milestone(
    milestone_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_development_milestone(db, current_user, milestone_id)


@router.post(
    "/preparation/communication/sessions",
    response_model=CommunicationSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def log_comm_session(
    payload: CommunicationSessionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_communication_session(db, current_user, payload)


@router.get("/progress/unified", response_model=UnifiedProgressResponse)
def read_unified_progress(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_unified_progress(db, current_user)


@router.get("/preparation/mentor-context", response_model=MentorPreparationContextResponse)
def read_mentor_preparation_context(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_mentor_preparation_context(db, current_user)
