from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InterviewProgressCreate(BaseModel):

    question_id: str = Field(
        min_length=1,
        max_length=100,
    )


class InterviewProgressResponse(BaseModel):

    id: int

    user_id: int

    question_id: str

    completed_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )