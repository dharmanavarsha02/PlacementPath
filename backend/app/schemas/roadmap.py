from datetime import date

from pydantic import BaseModel, ConfigDict, Field


# Create a roadmap task
class RoadmapTaskCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    title: str = Field(
        min_length=1,
        max_length=200
    )

    description: str | None = None

    week_number: int = Field(
        ge=1
    )

    completed: bool = False

    due_date: date | None = None


# Update an existing roadmap task
class RoadmapTaskUpdate(RoadmapTaskCreate):
    pass


# Return roadmap task details
class RoadmapTaskResponse(RoadmapTaskCreate):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int

    user_id: int