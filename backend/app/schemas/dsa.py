from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DSAProblemCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    topic: str = Field(min_length=1, max_length=100)

    difficulty: Literal["Easy", "Medium", "Hard"]

    status: Literal[
        "Solved", "Attempted", "Revision"
    ] = "Attempted"

    problem_link: str | None = Field(
        default=None, max_length=2048
    )

    notes: str | None = None


class DSAProblemUpdate(DSAProblemCreate):
    pass


class DSAProblemResponse(DSAProblemCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    created_at: datetime