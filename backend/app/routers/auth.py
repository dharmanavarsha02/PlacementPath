from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.rate_limiter import rate_limiter
from app.database import get_db
from app.models.user import User

from app.schemas.auth import (
    UserRegister,
    UserResponse,
    UserLogin,
    TokenResponse,
)

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)

from app.core.dependencies import get_current_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


LOGIN_RATE_LIMIT_MAX = 20
LOGIN_RATE_LIMIT_WINDOW = 300
REGISTER_RATE_LIMIT_MAX = 10
REGISTER_RATE_LIMIT_WINDOW = 600


def _client_key(request: Request, email: str) -> str:
    ip = request.client.host if request.client else "unknown"
    return f"{ip}:{email.lower()}"


# Register with email and password
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: UserRegister,
    request: Request,
    db: Session = Depends(get_db),
):
    email = data.email.lower()
    allowed, retry_after = rate_limiter.check_and_record(
        bucket="auth_register",
        user_id=_client_key(request, email),
        max_requests=REGISTER_RATE_LIMIT_MAX,
        window_seconds=REGISTER_RATE_LIMIT_WINDOW,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many registration attempts. Please try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    name = data.name.strip()

    if not name:
        raise HTTPException(
            status_code=422,
            detail="Name cannot be blank",
        )

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    # Public registration always assigns the least-privileged 'student' role.
    new_user = User(
        name=name,
        email=email,
        hashed_password=hash_password(data.password),
        college=data.college,
        graduation_year=data.graduation_year,
        target_role=data.target_role,
        role="student",
    )

    db.add(new_user)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Registration conflicts with existing data",
        )

    db.refresh(new_user)

    return new_user


# Login with email and password
@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    data: UserLogin,
    request: Request,
    db: Session = Depends(get_db),
):
    email = data.email.lower()
    allowed, retry_after = rate_limiter.check_and_record(
        bucket="auth_login",
        user_id=_client_key(request, email),
        max_requests=LOGIN_RATE_LIMIT_MAX,
        window_seconds=LOGIN_RATE_LIMIT_WINDOW,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Wait {retry_after} seconds and try again.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.query(User).filter(
        User.email == email
    ).first()

    # Reject missing users, passwordless accounts,
    # and incorrect passwords.
    if (
        not user
        or not user.hashed_password
        or not verify_password(
            data.password,
            user.hashed_password,
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact your administrator.",
        )

    access_token = create_access_token(user.id)

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


# Get currently authenticated user
@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user