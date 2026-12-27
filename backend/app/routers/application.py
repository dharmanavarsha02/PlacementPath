from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.activity import Activity
from app.models.application import Application
from app.models.user import User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationUpdate,
)

router = APIRouter(
    prefix="/applications",
    tags=["Job Applications"],
)


@router.post("", response_model=ApplicationResponse, status_code=201)
def create_application(
    application: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company_clean = application.company_name.strip()
    role_clean = application.job_role.strip()
    if not company_clean or not role_clean:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Company name and job role are required.",
        )

    if not application.allow_duplicate:
        existing = db.scalar(
            select(Application).where(
                Application.user_id == current_user.id,
                func.lower(Application.company_name) == company_clean.lower(),
                func.lower(Application.job_role) == role_clean.lower(),
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"An application for {company_clean} ({role_clean}) already exists "
                    f"with status '{existing.status}'. Update the existing entry instead."
                ),
            )

    payload = application.model_dump(exclude={"allow_duplicate"})
    payload["company_name"] = company_clean
    payload["job_role"] = role_clean
    now_iso = datetime.now(timezone.utc).isoformat()
    initial_history = [
        {
            "status": payload["status"],
            "changed_at": now_iso,
            "note": "Application record created",
        }
    ]

    new_application = Application(
        user_id=current_user.id,
        status_history=initial_history,
        **payload,
    )

    db.add(new_application)
    db.add(
        Activity(
            user_id=current_user.id,
            activity_type="application-created",
            label=f"Tracked application: {company_clean} — {role_clean} ({payload['status']})",
        )
    )
    db.commit()
    db.refresh(new_application)

    return new_application


@router.get("", response_model=list[ApplicationResponse])
def get_applications(
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Application)
        .where(Application.user_id == current_user.id)
        .order_by(Application.application_date.desc(), Application.id.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(statement).all()


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = db.scalar(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
    )

    if application is None:
        raise HTTPException(404, "Application not found")

    return application


@router.put("/{application_id}", response_model=ApplicationResponse)
def update_application(
    application_id: int,
    updated_data: ApplicationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = db.scalar(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
    )

    if application is None:
        raise HTTPException(404, "Application not found")

    updates = updated_data.model_dump(exclude_unset=True)
    status_note = updates.pop("status_note", None)
    previous_status = application.status

    for key, value in updates.items():
        if key in {
            "company_name",
            "job_role",
            "application_date",
            "status",
        } and value is None:
            raise HTTPException(422, f"{key} cannot be null")
        if key in ("company_name", "job_role") and isinstance(value, str):
            value = value.strip()
        setattr(application, key, value)

    if "status" in updates and application.status != previous_status:
        history = list(application.status_history or [])
        history.append(
            {
                "from_status": previous_status,
                "status": application.status,
                "changed_at": datetime.now(timezone.utc).isoformat(),
                "note": (status_note or f"Status updated from {previous_status} to {application.status}").strip(),
            }
        )
        application.status_history = history
        db.add(
            Activity(
                user_id=current_user.id,
                activity_type="application-updated",
                label=f"Updated {application.company_name} ({application.job_role}) → {application.status}",
            )
        )

    db.commit()
    db.refresh(application)

    return application


@router.delete("/{application_id}", status_code=204)
def delete_application(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = db.scalar(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
    )

    if application is None:
        raise HTTPException(404, "Application not found")

    db.delete(application)
    db.commit()

    return Response(status_code=204)
