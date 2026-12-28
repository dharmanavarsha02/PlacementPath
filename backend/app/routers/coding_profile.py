from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.activity import Activity
from app.models.coding_profile import CodingProfile
from app.models.user import User
from app.schemas.coding_profile import (
    CodingProfileCreate,
    CodingProfileResponse,
    CodingProfileUpdate,
    CodingProfilesSummaryResponse,
    PlatformCapabilityResponse,
)
from app.services.coding_platform_service import (
    CODING_PLATFORMS,
    build_profile_url,
    get_platform_config,
)
from app.services.leetcode_service import (
    LeetCodeRateLimitError,
    LeetCodeServiceError,
    LeetCodeUserNotFoundError,
    get_leetcode_stats,
)


router = APIRouter(
    prefix="/coding-profiles",
    tags=["Coding Profiles"],
)

SYNC_COOLDOWN_SECONDS = 30


# ==========================================
# SERIALIZATION & HELPER FUNCTIONS
# ==========================================

def serialize_profile(profile: CodingProfile) -> CodingProfileResponse:
    config = get_platform_config(profile.platform)

    goal_progress_percent: int | None = None
    if profile.target_solved and profile.target_solved > 0:
        solved = profile.total_solved or 0
        goal_progress_percent = min(
            100,
            round((solved / profile.target_solved) * 100),
        )

    verification_label = (
        "Verified owner"
        if profile.is_verified
        else "Linked username (unverified ownership)"
    )

    return CodingProfileResponse(
        id=profile.id,
        platform=profile.platform,
        platform_name=config.display_name,
        username=profile.username,
        profile_url=build_profile_url(profile.platform, profile.username),
        total_solved=profile.total_solved,
        easy_solved=profile.easy_solved,
        medium_solved=profile.medium_solved,
        hard_solved=profile.hard_solved,
        target_solved=profile.target_solved,
        goal_progress_percent=goal_progress_percent,
        sync_mode=profile.sync_mode,
        supports_auto_sync=config.supports_auto_sync,
        is_verified=profile.is_verified,
        verification_label=verification_label,
        integration_note=config.integration_note,
        last_synced=profile.last_synced,
        last_sync_status=profile.last_sync_status,
        last_sync_error=profile.last_sync_error,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def get_owned_profile(
    db: Session,
    profile_id: int,
    user_id: int,
) -> CodingProfile:
    profile = db.scalar(
        select(CodingProfile).where(
            CodingProfile.id == profile_id,
            CodingProfile.user_id == user_id,
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coding profile not found.",
        )
    return profile


def compute_manual_counts(
    total_solved: int | None,
    easy_solved: int | None,
    medium_solved: int | None,
    hard_solved: int | None,
) -> tuple[int | None, int | None, int | None, int | None]:
    has_breakdown = any(
        value is not None
        for value in (easy_solved, medium_solved, hard_solved)
    )
    breakdown_sum = (easy_solved or 0) + (medium_solved or 0) + (hard_solved or 0)

    if total_solved is not None and total_solved < breakdown_sum:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Total solved cannot be less than Easy + Medium + Hard solved.",
        )

    computed_total = total_solved
    if computed_total is None and has_breakdown:
        computed_total = breakdown_sum

    return computed_total, easy_solved, medium_solved, hard_solved


def record_profile_activity(db: Session, user_id: int, label: str) -> None:
    db.add(
        Activity(
            user_id=user_id,
            activity_type="coding-profile-synced",
            label=label[:500],
        )
    )


# ==========================================
# GET ALL CONNECTED PROFILES
# ==========================================

@router.get("/", response_model=list[CodingProfileResponse])
def get_profiles(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profiles = db.scalars(
        select(CodingProfile)
        .where(CodingProfile.user_id == current_user.id)
        .order_by(CodingProfile.created_at.asc(), CodingProfile.id.asc())
    ).all()

    return [serialize_profile(profile) for profile in profiles]


# ==========================================
# GET PROFILES SUMMARY & PLATFORM CAPABILITIES
# ==========================================

@router.get("/summary", response_model=CodingProfilesSummaryResponse)
def get_profiles_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profiles = db.scalars(
        select(CodingProfile)
        .where(CodingProfile.user_id == current_user.id)
        .order_by(CodingProfile.created_at.asc(), CodingProfile.id.asc())
    ).all()

    serialized = [serialize_profile(profile) for profile in profiles]

    combined_total = sum(p.total_solved or 0 for p in profiles)
    combined_easy = sum(p.easy_solved or 0 for p in profiles)
    combined_medium = sum(p.medium_solved or 0 for p in profiles)
    combined_hard = sum(p.hard_solved or 0 for p in profiles)
    combined_target = sum(p.target_solved or 0 for p in profiles)

    overall_goal_progress: int | None = None
    if combined_target > 0:
        overall_goal_progress = min(
            100,
            round((combined_total / combined_target) * 100),
        )

    platform_capabilities = [
        PlatformCapabilityResponse(
            id=cfg.id,
            display_name=cfg.display_name,
            sync_mode=cfg.sync_mode,
            supports_auto_sync=cfg.supports_auto_sync,
            username_hint=cfg.username_hint,
            integration_note=cfg.integration_note,
        )
        for cfg in CODING_PLATFORMS.values()
    ]

    return CodingProfilesSummaryResponse(
        profiles=serialized,
        platforms=platform_capabilities,
        connected_count=len(profiles),
        auto_synced_count=sum(1 for p in profiles if p.sync_mode == "auto_public"),
        manual_count=sum(1 for p in profiles if p.sync_mode == "manual"),
        combined_total_solved=combined_total,
        combined_easy_solved=combined_easy,
        combined_medium_solved=combined_medium,
        combined_hard_solved=combined_hard,
        combined_target_solved=combined_target,
        overall_goal_progress_percent=overall_goal_progress,
    )


# ==========================================
# CONNECT A CODING PROFILE
# ==========================================

@router.post(
    "/connect",
    response_model=CodingProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def connect_profile(
    data: CodingProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing_profile = db.scalar(
        select(CodingProfile).where(
            CodingProfile.user_id == current_user.id,
            CodingProfile.platform == data.platform,
        )
    )

    if existing_profile is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This platform is already connected. Refresh or edit it instead.",
        )

    config = get_platform_config(data.platform)
    now = datetime.now(timezone.utc)

    username = data.username
    total_solved: int | None = None
    easy_solved: int | None = None
    medium_solved: int | None = None
    hard_solved: int | None = None
    last_synced: datetime | None = None
    last_sync_status: str | None = None
    last_sync_error: str | None = None

    if data.platform == "leetcode":
        try:
            stats = get_leetcode_stats(username)
            username = str(stats["username"])
            total_solved = int(stats["total_solved"])
            easy_solved = int(stats["easy_solved"])
            medium_solved = int(stats["medium_solved"])
            hard_solved = int(stats["hard_solved"])
            last_synced = now
            last_sync_status = "synced"
        except LeetCodeUserNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc
        except LeetCodeRateLimitError as exc:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(exc),
            ) from exc
        except LeetCodeServiceError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
    else:
        total_solved, easy_solved, medium_solved, hard_solved = compute_manual_counts(
            data.total_solved,
            data.easy_solved,
            data.medium_solved,
            data.hard_solved,
        )
        if any(v is not None for v in (total_solved, easy_solved, medium_solved, hard_solved)):
            last_synced = now
            last_sync_status = "manual"
        else:
            last_sync_status = "pending"

    profile = CodingProfile(
        user_id=current_user.id,
        platform=data.platform,
        username=username,
        total_solved=total_solved,
        easy_solved=easy_solved,
        medium_solved=medium_solved,
        hard_solved=hard_solved,
        target_solved=data.target_solved,
        sync_mode=config.sync_mode,
        is_verified=False,
        last_synced=last_synced,
        last_sync_status=last_sync_status,
        last_sync_error=last_sync_error,
    )

    db.add(profile)
    record_profile_activity(
        db,
        current_user.id,
        f"Connected {config.display_name} profile (@{username})",
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to connect this profile. It may already exist.",
        )

    db.refresh(profile)
    return serialize_profile(profile)


# ==========================================
# SYNCHRONIZE A CONNECTED CODING PROFILE
# ==========================================

@router.post(
    "/{profile_id}/sync",
    response_model=CodingProfileResponse,
)
def sync_profile(
    profile_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = get_owned_profile(db, profile_id, current_user.id)
    config = get_platform_config(profile.platform)

    if not config.supports_auto_sync:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Automatic synchronization is not officially supported for "
                f"{config.display_name}. Update your solved counts manually instead."
            ),
        )

    now = datetime.now(timezone.utc)
    if profile.last_synced is not None:
        last_synced_utc = (
            profile.last_synced
            if profile.last_synced.tzinfo is not None
            else profile.last_synced.replace(tzinfo=timezone.utc)
        )
        elapsed = (now - last_synced_utc).total_seconds()
        if elapsed < SYNC_COOLDOWN_SECONDS:
            wait_seconds = max(1, int(SYNC_COOLDOWN_SECONDS - elapsed))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Please wait {wait_seconds} seconds before syncing "
                    f"{config.display_name} again."
                ),
                headers={"Retry-After": str(wait_seconds)},
            )

    previous_total = profile.total_solved or 0

    try:
        stats = get_leetcode_stats(profile.username)
    except LeetCodeUserNotFoundError as exc:
        profile.last_sync_status = "failed"
        profile.last_sync_error = str(exc)[:500]
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except LeetCodeRateLimitError as exc:
        profile.last_sync_status = "failed"
        profile.last_sync_error = str(exc)[:500]
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except LeetCodeServiceError as exc:
        profile.last_sync_status = "failed"
        profile.last_sync_error = str(exc)[:500]
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    profile.username = str(stats["username"])
    profile.total_solved = int(stats["total_solved"])
    profile.easy_solved = int(stats["easy_solved"])
    profile.medium_solved = int(stats["medium_solved"])
    profile.hard_solved = int(stats["hard_solved"])
    profile.last_synced = now
    profile.last_sync_status = "synced"
    profile.last_sync_error = None

    solved_delta = (profile.total_solved or 0) - previous_total
    if solved_delta > 0:
        record_profile_activity(
            db,
            current_user.id,
            f"Synced {config.display_name} (+{solved_delta} solved, {profile.total_solved} total)",
        )

    db.commit()
    db.refresh(profile)
    return serialize_profile(profile)


# ==========================================
# UPDATE GOAL, USERNAME, OR MANUAL PROGRESS
# ==========================================

@router.patch(
    "/{profile_id}",
    response_model=CodingProfileResponse,
)
def update_profile(
    profile_id: int,
    data: CodingProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = get_owned_profile(db, profile_id, current_user.id)
    config = get_platform_config(profile.platform)
    fields_set = data.model_fields_set

    manual_stat_fields = {
        "total_solved",
        "easy_solved",
        "medium_solved",
        "hard_solved",
    }
    updating_manual_stats = bool(fields_set & manual_stat_fields)

    if config.supports_auto_sync and updating_manual_stats:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"{config.display_name} statistics are synced automatically from "
                "your public profile and cannot be edited manually."
            ),
        )

    now = datetime.now(timezone.utc)

    if "username" in fields_set:
        if data.username is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Username cannot be null.",
            )
        if data.username != profile.username:
            if profile.platform == "leetcode":
                try:
                    stats = get_leetcode_stats(data.username)
                except LeetCodeUserNotFoundError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=str(exc),
                    ) from exc
                except LeetCodeRateLimitError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail=str(exc),
                    ) from exc
                except LeetCodeServiceError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail=str(exc),
                    ) from exc

                profile.username = str(stats["username"])
                profile.total_solved = int(stats["total_solved"])
                profile.easy_solved = int(stats["easy_solved"])
                profile.medium_solved = int(stats["medium_solved"])
                profile.hard_solved = int(stats["hard_solved"])
                profile.last_synced = now
                profile.last_sync_status = "synced"
                profile.last_sync_error = None
            else:
                profile.username = data.username

    if "target_solved" in fields_set:
        profile.target_solved = data.target_solved

    if updating_manual_stats and not config.supports_auto_sync:
        new_easy = (
            data.easy_solved
            if "easy_solved" in fields_set
            else profile.easy_solved
        )
        new_medium = (
            data.medium_solved
            if "medium_solved" in fields_set
            else profile.medium_solved
        )
        new_hard = (
            data.hard_solved
            if "hard_solved" in fields_set
            else profile.hard_solved
        )
        new_total = (
            data.total_solved
            if "total_solved" in fields_set
            else None
            if any(k in fields_set for k in ("easy_solved", "medium_solved", "hard_solved"))
            else profile.total_solved
        )

        computed_total, new_easy, new_medium, new_hard = compute_manual_counts(
            new_total,
            new_easy,
            new_medium,
            new_hard,
        )

        previous_total = profile.total_solved or 0
        profile.total_solved = computed_total
        profile.easy_solved = new_easy
        profile.medium_solved = new_medium
        profile.hard_solved = new_hard
        profile.last_synced = now
        profile.last_sync_status = "manual"
        profile.last_sync_error = None

        if (computed_total or 0) > previous_total:
            delta = (computed_total or 0) - previous_total
            record_profile_activity(
                db,
                current_user.id,
                f"Updated {config.display_name} progress (+{delta} solved, {computed_total} total)",
            )

    db.commit()
    db.refresh(profile)
    return serialize_profile(profile)


# ==========================================
# DISCONNECT A CODING PROFILE
# ==========================================

@router.delete("/{profile_id}")
def disconnect_profile(
    profile_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = get_owned_profile(db, profile_id, current_user.id)

    db.delete(profile)
    db.commit()

    return {
        "message": "Coding profile disconnected successfully."
    }
