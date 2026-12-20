from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.dsa_problem import DSAProblem

from app.schemas.dsa import (
    DSAProblemCreate,
    DSAProblemUpdate,
    DSAProblemResponse,
)


router = APIRouter(
    prefix="/dsa",
    tags=["DSA Tracker"]
)


# 1. CREATE a DSA problem
@router.post(
    "",
    response_model=DSAProblemResponse,
    status_code=201
)
def create_problem(
    problem: DSAProblemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    new_problem = DSAProblem(
        user_id=current_user.id,
        **problem.model_dump()
    )

    db.add(new_problem)
    db.commit()
    db.refresh(new_problem)

    return new_problem


# 2. READ all DSA problems
@router.get(
    "",
    response_model=list[DSAProblemResponse]
)
def get_problems(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    statement = (
        select(DSAProblem)
        .where(DSAProblem.user_id == current_user.id)
        .order_by(DSAProblem.created_at.desc())
    )

    problems = db.scalars(statement).all()

    return problems


# 3. UPDATE a DSA problem
@router.put(
    "/{problem_id}",
    response_model=DSAProblemResponse
)
def update_problem(
    problem_id: int,
    updated_data: DSAProblemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    statement = select(DSAProblem).where(
        DSAProblem.id == problem_id,
        DSAProblem.user_id == current_user.id
    )

    problem = db.scalar(statement)

    if problem is None:
        raise HTTPException(
            status_code=404,
            detail="DSA problem not found"
        )

    for key, value in updated_data.model_dump().items():
        setattr(problem, key, value)

    db.commit()
    db.refresh(problem)

    return problem


# 4. DELETE a DSA problem
@router.delete(
    "/{problem_id}",
    status_code=204
)
def delete_problem(
    problem_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    statement = select(DSAProblem).where(
        DSAProblem.id == problem_id,
        DSAProblem.user_id == current_user.id
    )

    problem = db.scalar(statement)

    if problem is None:
        raise HTTPException(
            status_code=404,
            detail="DSA problem not found"
        )

    db.delete(problem)
    db.commit()

    return Response(status_code=204)