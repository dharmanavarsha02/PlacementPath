from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User
from app.models.roadmap_task import RoadmapTask

from app.schemas.roadmap import (
    RoadmapTaskCreate,
    RoadmapTaskUpdate,
    RoadmapTaskResponse,
)


router = APIRouter(
    prefix="/roadmap",
    tags=["Learning Roadmap"],
)


# ==========================================
# GET ALL ROADMAP TASKS
# ==========================================

@router.get(
    "",
    response_model=list[RoadmapTaskResponse],
)
def get_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    tasks = db.scalars(
        select(RoadmapTask)
        .where(
            RoadmapTask.user_id == current_user.id
        )
        .order_by(
            RoadmapTask.week_number.asc(),
            RoadmapTask.id.asc(),
        )
    ).all()

    return tasks


# ==========================================
# CREATE ROADMAP TASK
# ==========================================

@router.post(
    "",
    response_model=RoadmapTaskResponse,
    status_code=201,
)
def create_task(
    task: RoadmapTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    new_task = RoadmapTask(
        user_id=current_user.id,
        **task.model_dump(),
    )

    db.add(new_task)

    db.commit()

    db.refresh(new_task)

    return new_task


# ==========================================
# UPDATE ROADMAP TASK
# ==========================================

@router.put(
    "/{task_id}",
    response_model=RoadmapTaskResponse,
)
def update_task(
    task_id: int,
    task: RoadmapTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    existing_task = db.scalar(
        select(RoadmapTask).where(
            RoadmapTask.id == task_id,
            RoadmapTask.user_id == current_user.id,
        )
    )

    if existing_task is None:

        raise HTTPException(
            status_code=404,
            detail="Roadmap task not found.",
        )

    for key, value in task.model_dump().items():

        setattr(existing_task, key, value)

    db.commit()

    db.refresh(existing_task)

    return existing_task


# ==========================================
# DELETE ROADMAP TASK
# ==========================================

@router.delete(
    "/{task_id}",
    status_code=204,
)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    existing_task = db.scalar(
        select(RoadmapTask).where(
            RoadmapTask.id == task_id,
            RoadmapTask.user_id == current_user.id,
        )
    )

    if existing_task is None:

        raise HTTPException(
            status_code=404,
            detail="Roadmap task not found.",
        )

    db.delete(existing_task)

    db.commit()

    return Response(status_code=204)