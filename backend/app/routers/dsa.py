from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.dsa_problem import DSAProblem
from app.models.dsa_completion import DSACompletion
from app.models.activity import Activity

from app.schemas.dsa import (
    DSAProblemCreate,
    DSAProblemUpdate,
    DSAProblemResponse,
)


router = APIRouter(
    prefix="/dsa",
    tags=["DSA Tracker"]
)


# Record completion only once per problem
def record_dsa_completion(
    db: Session,
    problem: DSAProblem
):
    statement = (
        insert(DSACompletion)
        .values(
            problem_id=problem.id,
            user_id=problem.user_id
        )
        .on_conflict_do_nothing(
            index_elements=["problem_id"]
        )
        .returning(DSACompletion.problem_id)
    )

    completion_id = db.execute(statement).scalar_one_or_none()

    if completion_id is not None:
        if problem.next_revision_at is None:
            initial_days = {"Easy": 7, "Medium": 3, "Hard": 2}.get(
                problem.difficulty,
                3,
            )
            problem.next_revision_at = datetime.now(timezone.utc) + timedelta(
                days=initial_days
            )

        activity = Activity(
            user_id=problem.user_id,
            activity_type="problem-solved",
            label=f"Solved {problem.title}"
        )

        db.add(activity)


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
    db.flush()

    if new_problem.status == "Solved":
        record_dsa_completion(db, new_problem)

    db.commit()
    db.refresh(new_problem)

    return new_problem


# 2. READ all DSA problems
@router.get(
    "",
    response_model=list[DSAProblemResponse]
)
def get_problems(
    limit: int = Query(default=500, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    statement = (
        select(DSAProblem)
        .where(DSAProblem.user_id == current_user.id)
        .order_by(DSAProblem.created_at.desc())
        .limit(limit)
        .offset(offset)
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
    statement = (
        select(DSAProblem)
        .where(
            DSAProblem.id == problem_id,
            DSAProblem.user_id == current_user.id
        )
        .with_for_update()
    )

    problem = db.scalar(statement)

    if problem is None:
        raise HTTPException(
            status_code=404,
            detail="DSA problem not found"
        )

    previous_status = problem.status

    for key, value in updated_data.model_dump().items():
        setattr(problem, key, value)

    if (
        previous_status != "Solved"
        and problem.status == "Solved"
    ):
        record_dsa_completion(db, problem)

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