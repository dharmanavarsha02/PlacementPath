from datetime import date, datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User
from app.models.daily_task import DailyTask

from app.schemas.daily_task import (
    DailyTaskCreate,
    DailyTaskUpdate,
    DailyTaskStatusUpdate,
    DailyTaskResponse,
)


router = APIRouter(
    prefix="/daily-tasks",
    tags=["Daily Tasks"],
)


# ==========================================
# FIND TASK BELONGING TO CURRENT USER
# ==========================================

def get_user_task(
    task_id: int,
    user_id: int,
    db: Session,
):

    task = db.scalar(
        select(DailyTask).where(
            DailyTask.id == task_id,
            DailyTask.user_id == user_id,
        )
    )

    if task is None:

        raise HTTPException(
            status_code=404,
            detail="Task not found.",
        )

    return task


# ==========================================
# VALIDATE TASK TITLE
# ==========================================

def validate_title(title: str):

    title = title.strip()

    if not title:

        raise HTTPException(
            status_code=422,
            detail="Task title cannot be empty.",
        )

    return title


# ==========================================
# UPDATE COMPLETION TIMESTAMP
# ==========================================

def set_completion(
    task: DailyTask,
    completed: bool,
):

    if completed and not task.completed:

        task.completed_at = datetime.now(
            timezone.utc
        )

    elif not completed:

        task.completed_at = None

    task.completed = completed


# ==========================================
# GET ALL DAILY TASKS
# ==========================================

@router.get(
    "",
    response_model=list[DailyTaskResponse],
)
def get_daily_tasks(
    due_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    query = select(DailyTask).where(
        DailyTask.user_id == current_user.id
    )

    if due_date is not None:

        query = query.where(
            DailyTask.due_date == due_date
        )

    query = query.order_by(
        DailyTask.due_date.desc(),
        DailyTask.id.desc(),
    )

    return db.scalars(query).all()


# ==========================================
# GET SINGLE DAILY TASK
# ==========================================

@router.get(
    "/{task_id}",
    response_model=DailyTaskResponse,
)
def get_daily_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return get_user_task(
        task_id,
        current_user.id,
        db,
    )


# ==========================================
# CREATE DAILY TASK
# ==========================================

@router.post(
    "",
    response_model=DailyTaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_daily_task(
    payload: DailyTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    task = DailyTask(
        user_id=current_user.id,
        title=validate_title(payload.title),
        due_date=payload.due_date,
        completed=False,
        completed_at=None,
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task


# ==========================================
# UPDATE DAILY TASK
# ==========================================

@router.put(
    "/{task_id}",
    response_model=DailyTaskResponse,
)
def update_daily_task(
    task_id: int,
    payload: DailyTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    task = get_user_task(
        task_id,
        current_user.id,
        db,
    )

    task.title = validate_title(
        payload.title
    )

    task.due_date = payload.due_date

    set_completion(
        task,
        payload.completed,
    )

    db.commit()
    db.refresh(task)

    return task


# ==========================================
# UPDATE TASK COMPLETION STATUS
# ==========================================

@router.patch(
    "/{task_id}/status",
    response_model=DailyTaskResponse,
)
def update_daily_task_status(
    task_id: int,
    payload: DailyTaskStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    task = get_user_task(
        task_id,
        current_user.id,
        db,
    )

    set_completion(
        task,
        payload.completed,
    )

    db.commit()
    db.refresh(task)

    return task


# ==========================================
# DELETE DAILY TASK
# ==========================================

@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_daily_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    task = get_user_task(
        task_id,
        current_user.id,
        db,
    )

    db.delete(task)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )