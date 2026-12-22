from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ActivityType = Literal[
    "problem-solved",
    "task-completed",
    "skill-updated",
    "milestone-completed",
    "interview-question-completed",
    "application-submitted",
    "application-updated",
    "portfolio-updated"
]


# CREATE ACTIVITY

class ActivityCreate(BaseModel):

    activity_type: ActivityType

    label: str = Field(
        min_length=1,
        max_length=500
    )


# ACTIVITY RESPONSE

class ActivityResponse(BaseModel):

    id: int

    user_id: int

    activity_type: str

    label: str

    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )