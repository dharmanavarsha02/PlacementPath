from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.skill import Skill
from app.models.user import User
from app.schemas.skill import (
    SkillCreate,
    SkillUpdate,
    SkillResponse,
)


router = APIRouter(
    prefix="/skills",
    tags=["Skills Tracker"],
)


# Create a new skill
@router.post(
    "",
    response_model=SkillResponse,
    status_code=201,
)
def create_skill(
    skill: SkillCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    new_skill = Skill(
        user_id=current_user.id,
        **skill.model_dump(),
    )

    db.add(new_skill)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to save skill. The skill may already exist.",
        )

    db.refresh(new_skill)

    return new_skill


# Retrieve all skills
@router.get(
    "",
    response_model=list[SkillResponse],
)
def get_skills(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    skills = db.scalars(
        select(Skill)
        .where(Skill.user_id == current_user.id)
        .order_by(Skill.id.desc())
    ).all()

    return skills


# Update an existing skill
@router.put(
    "/{skill_id}",
    response_model=SkillResponse,
)
def update_skill(
    skill_id: int,
    skill: SkillUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    existing_skill = db.scalar(
        select(Skill).where(
            Skill.id == skill_id,
            Skill.user_id == current_user.id,
        )
    )

    if existing_skill is None:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    for key, value in skill.model_dump().items():
        setattr(existing_skill, key, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update skill. The skill name may already exist.",
        )

    db.refresh(existing_skill)

    return existing_skill


# Delete a skill
@router.delete(
    "/{skill_id}",
    status_code=204,
)
def delete_skill(
    skill_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    existing_skill = db.scalar(
        select(Skill).where(
            Skill.id == skill_id,
            Skill.user_id == current_user.id,
        )
    )

    if existing_skill is None:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    db.delete(existing_skill)
    db.commit()

    return Response(status_code=204)