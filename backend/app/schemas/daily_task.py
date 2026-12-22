from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


# ==========================================
# CREATE DAILY TASK
# ==========================================

class DailyTaskCreate(BaseModel):

    title: str = Field(
        min_length=1,
        max_length=255,
    )

    due_date: date


# ==========================================
# UPDATE DAILY TASK
# ==========================================

class DailyTaskUpdate(BaseModel):

    title: str = Field(
        min_length=1,
        max_length=255,
    )

    due_date: date

    completed: bool = False


# ==========================================
# UPDATE TASK COMPLETION STATUS
# ==========================================

class DailyTaskStatusUpdate(BaseModel):

    completed: bool


# ==========================================
# DAILY TASK RESPONSE
# ==========================================

class DailyTaskResponse(BaseModel):

    id: int

    user_id: int

    title: str

    due_date: date

    completed: bool

    completed_at: datetime | None = None

    created_at: datetime

    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )