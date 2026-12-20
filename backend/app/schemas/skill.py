from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# Schema for creating a skill
class SkillCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    skill_name: str = Field(
        min_length=1,
        max_length=150
    )

    proficiency: int = Field(
        default=0,
        ge=0,
        le=100
    )

    status: Literal[
        "Learning",
        "Completed"
    ] = "Learning"


# Schema for updating a skill
class SkillUpdate(SkillCreate):
    pass


# Schema for returning skill data
class SkillResponse(SkillCreate):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    user_id: int