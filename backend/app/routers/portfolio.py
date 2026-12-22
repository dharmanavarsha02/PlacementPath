from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User
from app.models.portfolio import Portfolio, Project, Certification

from app.schemas.portfolio import (
    PortfolioUpdate,
    PortfolioResponse,
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    CertificationCreate,
    CertificationUpdate,
    CertificationResponse,
    CompletePortfolioResponse,
)


router = APIRouter(
    prefix="/portfolio",
    tags=["Resume & Portfolio"]
)


# ==========================================
# GET OR CREATE PORTFOLIO
# ==========================================

def get_or_create_portfolio(
    db: Session,
    user_id: int
):

    statement = select(Portfolio).where(
        Portfolio.user_id == user_id
    )

    portfolio = db.scalar(statement)

    if portfolio is None:

        portfolio = Portfolio(
            user_id=user_id
        )

        db.add(portfolio)

        try:
            db.commit()
            db.refresh(portfolio)

        except IntegrityError:
            db.rollback()
            portfolio = db.scalar(statement)

            if portfolio is None:
                raise

    return portfolio


# ==========================================
# GET COMPLETE PORTFOLIO
# ==========================================

@router.get(
    "",
    response_model=CompletePortfolioResponse
)
def get_portfolio(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    portfolio = get_or_create_portfolio(
        db,
        current_user.id
    )

    projects = db.scalars(
        select(Project)
        .where(Project.user_id == current_user.id)
        .order_by(Project.id.desc())
    ).all()

    certifications = db.scalars(
        select(Certification)
        .where(Certification.user_id == current_user.id)
        .order_by(Certification.id.desc())
    ).all()

    return {
        "profile": portfolio,
        "projects": projects,
        "certifications": certifications
    }


# ==========================================
# UPDATE PROFILE LINKS
# ==========================================

@router.put(
    "/profile",
    response_model=PortfolioResponse
)
def update_portfolio(
    payload: PortfolioUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    portfolio = get_or_create_portfolio(
        db,
        current_user.id
    )

    if "github" in payload.model_fields_set:
        portfolio.github = (
            str(payload.github)
            if payload.github
            else None
        )

    if "linkedin" in payload.model_fields_set:
        portfolio.linkedin = (
            str(payload.linkedin)
            if payload.linkedin
            else None
        )

    db.commit()
    db.refresh(portfolio)

    return portfolio


# ==========================================
# CREATE PROJECT
# ==========================================

@router.post(
    "/projects",
    response_model=ProjectResponse,
    status_code=201
)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    name = payload.name.strip()
    detail = payload.detail.strip()

    if not name or not detail:
        raise HTTPException(
            status_code=422,
            detail="Project name and description are required."
        )

    project = Project(
        user_id=current_user.id,
        name=name,
        detail=detail
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    return project


# ==========================================
# GET PROJECTS
# ==========================================

@router.get(
    "/projects",
    response_model=list[ProjectResponse]
)
def get_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return db.scalars(
        select(Project)
        .where(Project.user_id == current_user.id)
        .order_by(Project.id.desc())
    ).all()


# ==========================================
# UPDATE PROJECT
# ==========================================

@router.put(
    "/projects/{project_id}",
    response_model=ProjectResponse
)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.user_id == current_user.id
        )
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found."
        )

    name = payload.name.strip()
    detail = payload.detail.strip()

    if not name or not detail:
        raise HTTPException(
            status_code=422,
            detail="Project name and description are required."
        )

    project.name = name
    project.detail = detail

    db.commit()
    db.refresh(project)

    return project


# ==========================================
# DELETE PROJECT
# ==========================================

@router.delete(
    "/projects/{project_id}",
    status_code=204
)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.user_id == current_user.id
        )
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found."
        )

    db.delete(project)
    db.commit()

    return Response(status_code=204)


# ==========================================
# CREATE CERTIFICATION
# ==========================================

@router.post(
    "/certifications",
    response_model=CertificationResponse,
    status_code=201
)
def create_certification(
    payload: CertificationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    name = payload.name.strip()
    issuer = payload.issuer.strip()

    if not name or not issuer:
        raise HTTPException(
            status_code=422,
            detail="Certification name and issuer are required."
        )

    certification = Certification(
        user_id=current_user.id,
        name=name,
        issuer=issuer
    )

    db.add(certification)
    db.commit()
    db.refresh(certification)

    return certification


# ==========================================
# GET CERTIFICATIONS
# ==========================================

@router.get(
    "/certifications",
    response_model=list[CertificationResponse]
)
def get_certifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return db.scalars(
        select(Certification)
        .where(Certification.user_id == current_user.id)
        .order_by(Certification.id.desc())
    ).all()


# ==========================================
# UPDATE CERTIFICATION
# ==========================================

@router.put(
    "/certifications/{certification_id}",
    response_model=CertificationResponse
)
def update_certification(
    certification_id: int,
    payload: CertificationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    certification = db.scalar(
        select(Certification).where(
            Certification.id == certification_id,
            Certification.user_id == current_user.id
        )
    )

    if certification is None:
        raise HTTPException(
            status_code=404,
            detail="Certification not found."
        )

    name = payload.name.strip()
    issuer = payload.issuer.strip()

    if not name or not issuer:
        raise HTTPException(
            status_code=422,
            detail="Certification name and issuer are required."
        )

    certification.name = name
    certification.issuer = issuer

    db.commit()
    db.refresh(certification)

    return certification


# ==========================================
# DELETE CERTIFICATION
# ==========================================

@router.delete(
    "/certifications/{certification_id}",
    status_code=204
)
def delete_certification(
    certification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    certification = db.scalar(
        select(Certification).where(
            Certification.id == certification_id,
            Certification.user_id == current_user.id
        )
    )

    if certification is None:
        raise HTTPException(
            status_code=404,
            detail="Certification not found."
        )

    db.delete(certification)
    db.commit()

    return Response(status_code=204)

# ==========================================
# RESUME UPLOAD AND DOWNLOAD
# ==========================================

from pathlib import Path
from uuid import uuid4

from fastapi import File, UploadFile
from fastapi.responses import FileResponse

from app.schemas.portfolio import ResumeResponse


UPLOAD_DIR = Path.home() / ".placementpath" / "resumes"

UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True,
    mode=0o700
)

MAX_FILE_SIZE = 10 * 1024 * 1024


# ==========================================
# UPLOAD RESUME
# ==========================================

@router.post(
    "/resume",
    response_model=ResumeResponse
)
def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    original_name = (
        file.filename or "resume.pdf"
    ).replace("\\", "/").split("/")[-1]

    if len(original_name) > 255:
        raise HTTPException(
            status_code=400,
            detail="Filename is too long."
        )

    extension = Path(original_name).suffix.lower()

    if extension != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF resumes are supported."
        )

    content = file.file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Resume must be 10 MB or smaller."
        )

    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file."
        )

    portfolio = get_or_create_portfolio(
        db,
        current_user.id
    )

    old_path = portfolio.resume_path

    unique_filename = (
        f"{current_user.id}_{uuid4().hex}.pdf"
    )

    file_path = UPLOAD_DIR / unique_filename

    try:

        with file_path.open("xb") as output:
            output.write(content)

        file_path.chmod(0o600)

        portfolio.resume_name = original_name
        portfolio.resume_path = unique_filename

        db.commit()

    except Exception:

        db.rollback()
        file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="Unable to save resume."
        )

    if old_path:

        previous_file = UPLOAD_DIR / Path(old_path).name

        try:
            previous_file.unlink(missing_ok=True)
        except OSError:
            pass

    return {
        "message": "Resume uploaded successfully.",
        "resume_name": original_name
    }


# ==========================================
# DOWNLOAD RESUME
# ==========================================

@router.get("/resume")
def download_resume(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    portfolio = db.scalar(
        select(Portfolio).where(
            Portfolio.user_id == current_user.id
        )
    )

    if portfolio is None or not portfolio.resume_path:

        raise HTTPException(
            status_code=404,
            detail="No resume uploaded."
        )

    file_path = (
        UPLOAD_DIR / Path(portfolio.resume_path).name
    )

    if not file_path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Resume file not found."
        )

    return FileResponse(
        path=file_path,
        filename=portfolio.resume_name or "resume.pdf",
        media_type="application/pdf",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store"
        }
    )


# ==========================================
# DELETE RESUME
# ==========================================

@router.delete(
    "/resume",
    status_code=204
)
def delete_resume(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    portfolio = db.scalar(
        select(Portfolio).where(
            Portfolio.user_id == current_user.id
        )
    )

    if portfolio is None or not portfolio.resume_path:

        raise HTTPException(
            status_code=404,
            detail="No resume uploaded."
        )

    file_path = (
        UPLOAD_DIR / Path(portfolio.resume_path).name
    )

    portfolio.resume_name = None
    portfolio.resume_path = None

    db.commit()

    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        pass

    return Response(status_code=204)