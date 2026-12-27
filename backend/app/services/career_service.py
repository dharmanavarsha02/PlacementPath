"""Phase 6 Unified Career Consolidation Service.

Connects student profile, Resume Builder, JD Matching, Project & Portfolio,
Interview Preparation Studio, Company-Specific Prep, and Application tracking
strictly from real recorded PostgreSQL student data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import re
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.preparation_curriculum import TOPICS_BY_SLUG, TRACKS_BY_SLUG
from app.models.activity import Activity
from app.models.application import Application
from app.models.career import (
    CompanyPrepPlan,
    DEFAULT_RESUME_SECTION_ORDER,
    InterviewQuestionAttempt,
    ResumeBuilderVersion,
)
from app.models.coding_profile import CodingProfile
from app.models.job_opportunity import JobOpportunity, SavedOpportunity
from app.models.portfolio import Certification, Portfolio, Project
from app.models.preparation import CodingProblemAttempt, CommunicationSession, DevelopmentMilestone
from app.models.resume_analysis import ResumeAnalysis
from app.models.skill import Skill
from app.models.user import User
from app.routers.portfolio import UPLOAD_DIR, get_or_create_portfolio
from app.schemas.career import (
    CareerOverviewResponse,
    CareerProfileUpdateRequest,
    CompanyPrepCreateRequest,
    InterviewPracticeAttemptRequest,
    InterviewPracticeAttemptResponse,
    InterviewStudioResponse,
    ProjectWorkspaceResponse,
    ResumeJdMatchRequest,
    ResumeJdMatchResponse,
    ResumeVersionCreateRequest,
    ResumeVersionUpdateRequest,
    UpcomingCareerEvent,
)
from app.services.ai_assistant_service import ROLE_SKILL_BENCHMARKS, resolve_role_key
from app.services.interview_prep_service import (
    INTERVIEW_CATEGORIES,
    INTERVIEW_QUESTION_BANK,
    QUESTION_BY_KEY,
    build_interview_analytics,
    evaluate_interview_answer,
)
from app.services.onboarding_dashboard_service import get_or_create_student_profile
from app.services.readiness_service import compute_placement_readiness
from app.services.resume_analyzer_service import (
    extract_pdf_text,
    extract_skills_from_text,
)
from app.services.resume_pdf_service import resume_content_to_plain_text


JD_HONESTY_DISCLAIMER = (
    "This compatibility score is a deterministic keyword, skill, and profile comparison. "
    "Keyword overlap is NOT equivalent to recruiter evaluation, and no score guarantees ATS shortlisting or hiring."
)

INTERVIEW_STUDIO_DISCLAIMER = (
    "Interview evaluations are based strictly on your written text answers using a deterministic concept rubric "
    "(55% Concept Coverage + 25% Clarity & Structure + 20% Depth & Examples). "
    "PlacementPath does not perform automated voice, speech, or facial-expression evaluation."
)

COMPANY_PREP_DISCLAIMER = (
    "Role-based preparation items are generated deterministically from your pasted job description, "
    "recorded skills, and PlacementPath's verified curriculum. PlacementPath does not fabricate "
    "company-specific hiring rounds, insider patterns, or previously asked questions."
)

PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(reveal|dump|show)\s+(other\s+students|system\s+prompt|api\s*key|secret)", re.IGNORECASE),
    re.compile(r"<\s*script\b[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"on(error|load|click)\s*=", re.IGNORECASE),
)

DOMAIN_STOPWORDS: set[str] = {
    "about", "after", "apply", "build", "building", "candidate", "company", "create",
    "degree", "develop", "developer", "development", "engineer", "engineering", "experience",
    "fresher", "good", "have", "intern", "internship", "knowledge", "looking", "must",
    "opportunity", "position", "preferred", "problem", "project", "projects", "required",
    "requirements", "responsibilities", "role", "should", "skills", "software", "strong",
    "student", "students", "team", "technical", "understanding", "using", "with", "work",
    "working", "years", "your", "their", "this", "that", "from", "will", "into", "ability",
}


def sanitize_untrusted_text(raw: str | None) -> tuple[str, str | None]:
    """Strips HTML/script markup and flags prompt-injection payloads cleanly."""
    if not raw:
        return "", None
    flagged = any(p.search(raw) for p in PROMPT_INJECTION_PATTERNS)
    cleaned = re.sub(r"<\s*script\b[^>]*>.*?<\s*/\s*script\s*>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"javascript\s*:", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    notice = (
        "Potentially unsafe markup or prompt-injection text was stripped before deterministic analysis."
        if flagged
        else None
    )
    return cleaned, notice


# ==========================================
# CAREER OVERVIEW & INLINE PROFILE
# ==========================================


def get_upcoming_career_events(db: Session, user_id: int, limit: int = 8) -> list[UpcomingCareerEvent]:
    today = date.today()
    horizon = today + timedelta(days=30)
    apps = db.scalars(
        select(Application).where(Application.user_id == user_id)
    ).all()

    events: list[tuple[date, UpcomingCareerEvent]] = []
    for app in apps:
        if app.status in ("Rejected", "Withdrawn"):
            continue
        if app.interview_date is not None:
            iv_date = app.interview_date.date()
            if today <= iv_date <= horizon:
                events.append(
                    (
                        iv_date,
                        UpcomingCareerEvent(
                            application_id=app.id,
                            company_name=app.company_name,
                            job_role=app.job_role,
                            event_type="interview",
                            event_date=app.interview_date.isoformat(),
                            status=app.status,
                        ),
                    )
                )
        if app.deadline is not None and today <= app.deadline <= horizon:
            events.append(
                (
                    app.deadline,
                    UpcomingCareerEvent(
                        application_id=app.id,
                        company_name=app.company_name,
                        job_role=app.job_role,
                        event_type="deadline",
                        event_date=app.deadline.isoformat(),
                        status=app.status,
                    ),
                )
            )
        if app.follow_up_date is not None and today <= app.follow_up_date <= horizon:
            events.append(
                (
                    app.follow_up_date,
                    UpcomingCareerEvent(
                        application_id=app.id,
                        company_name=app.company_name,
                        job_role=app.job_role,
                        event_type="follow_up",
                        event_date=app.follow_up_date.isoformat(),
                        status=app.status,
                    ),
                )
            )

    events.sort(key=lambda item: item[0])
    return [ev for _, ev in events[:limit]]


def build_career_overview(db: Session, user: User) -> CareerOverviewResponse:
    profile = get_or_create_student_profile(db, user)
    portfolio = get_or_create_portfolio(db, user.id)
    readiness = compute_placement_readiness(db, user, persist_snapshot=False)

    skills = list(db.scalars(select(Skill).where(Skill.user_id == user.id)).all())
    projects = list(db.scalars(select(Project).where(Project.user_id == user.id)).all())
    certs = list(db.scalars(select(Certification).where(Certification.user_id == user.id)).all())
    milestones = list(
        db.scalars(select(DevelopmentMilestone).where(DevelopmentMilestone.user_id == user.id)).all()
    )
    comm_sessions = list(
        db.scalars(select(CommunicationSession).where(CommunicationSession.user_id == user.id)).all()
    )
    apps = list(db.scalars(select(Application).where(Application.user_id == user.id)).all())
    saved_opps = list(
        db.scalars(select(SavedOpportunity).where(SavedOpportunity.user_id == user.id)).all()
    )
    coding_profiles = list(
        db.scalars(select(CodingProfile).where(CodingProfile.user_id == user.id)).all()
    )
    resume_versions = list(
        db.scalars(select(ResumeBuilderVersion).where(ResumeBuilderVersion.user_id == user.id)).all()
    )
    company_plans = list(
        db.scalars(select(CompanyPrepPlan).where(CompanyPrepPlan.user_id == user.id)).all()
    )
    iq_attempts = list(
        db.scalars(select(InterviewQuestionAttempt).where(InterviewQuestionAttempt.user_id == user.id)).all()
    )
    coding_attempts = list(
        db.scalars(select(CodingProblemAttempt).where(CodingProblemAttempt.user_id == user.id)).all()
    )
    unique_indep_solved = len(
        {a.problem_key for a in coding_attempts if a.attempt_status == "solved_independently"}
    )

    upcoming_events = get_upcoming_career_events(db, user.id)
    has_uploaded_resume = bool(portfolio.resume_name and portfolio.resume_path)

    next_actions: list[dict[str, str]] = []
    if not resume_versions and not has_uploaded_resume:
        next_actions.append(
            {
                "title": "Build your first ATS-friendly resume",
                "reason": "Seed a clean structured resume from your real profile, skills, and projects and export to PDF.",
                "target": "resume-builder",
                "cta": "Open Resume Builder",
            }
        )
    if len(projects) < 2:
        next_actions.append(
            {
                "title": "Document at least 2 strong portfolio projects",
                "reason": "Add architecture overview, tech stack, and verified metrics for project-based interviews.",
                "target": "portfolio",
                "cta": "Open Projects & Portfolio",
            }
        )
    if len(iq_attempts) == 0:
        next_actions.append(
            {
                "title": "Record your first written interview answer",
                "reason": "Practise DSA, Core CS, Project-Based, or HR questions and flag weak areas for reattempt.",
                "target": "Interview Preparation",
                "cta": "Open Interview Studio",
            }
        )
    if len(company_plans) == 0 and (saved_opps or apps):
        next_actions.append(
            {
                "title": "Create a Company-Specific Prep Plan",
                "reason": "Turn a saved opportunity or active application JD into a targeted preparation roadmap.",
                "target": "company-prep",
                "cta": "Create Company Prep",
            }
        )
    if not next_actions:
        next_actions.append(
            {
                "title": "Match your resume against a target Job Description",
                "reason": "Identify exact missing skills and keywords before applying.",
                "target": "analyzer",
                "cta": "Run JD Match",
            }
        )

    return CareerOverviewResponse(
        profile={
            "name": user.name,
            "email": user.email,
            "college": user.college,
            "graduation_year": user.graduation_year,
            "target_role": user.target_role or "Software Engineer",
            "degree": profile.degree,
            "branch": profile.branch,
            "current_academic_year": profile.current_academic_year,
            "cgpa": profile.cgpa,
            "target_placement_date": (
                profile.target_placement_date.isoformat() if profile.target_placement_date else None
            ),
            "opportunity_preference": profile.opportunity_preference,
            "expected_salary_range": profile.expected_salary_range,
            "daily_study_minutes": profile.daily_study_minutes,
            "enabled_tracks": list(profile.enabled_tracks or []),
            "phone": portfolio.phone,
            "location": portfolio.location,
            "headline": portfolio.headline,
            "github": portfolio.github,
            "linkedin": portfolio.linkedin,
            "portfolio_url": portfolio.portfolio_url,
            "achievements": list(portfolio.achievements or []),
        },
        readiness_score=readiness.overall_score,
        readiness_band=readiness.readiness_band,
        readiness_strengths=readiness.strengths,
        readiness_gaps=readiness.focus_areas,
        readiness_disclaimer=readiness.disclaimer,
        stats={
            "skills_count": len(skills),
            "projects_count": len(projects),
            "completed_projects_count": sum(1 for p in projects if p.status in ("Completed", "Deployed")),
            "dev_milestones_completed": sum(1 for m in milestones if m.status == "completed"),
            "certifications_count": len(certs),
            "achievements_count": len(portfolio.achievements or []),
            "communication_sessions_count": len(comm_sessions),
            "coding_profiles_count": len(coding_profiles),
            "independent_dsa_solved": unique_indep_solved,
            "interview_practice_attempts": len(iq_attempts),
            "applications_count": len(apps),
            "saved_opportunities_count": len(saved_opps),
        },
        upcoming_events=upcoming_events,
        resume_versions_count=len(resume_versions),
        has_uploaded_resume=has_uploaded_resume,
        uploaded_resume_name=portfolio.resume_name if has_uploaded_resume else None,
        company_prep_count=len(company_plans),
        next_actions=next_actions[:4],
        external_ai_resume_consent=bool(portfolio.external_ai_resume_consent),
    )


def update_career_profile(
    db: Session,
    user: User,
    payload: CareerProfileUpdateRequest,
) -> CareerOverviewResponse:
    profile = get_or_create_student_profile(db, user)
    portfolio = get_or_create_portfolio(db, user.id)
    fields = payload.model_fields_set

    if "name" in fields and payload.name:
        user.name = payload.name.strip()
    if "college" in fields:
        user.college = payload.college.strip() if payload.college else None
    if "graduation_year" in fields:
        user.graduation_year = payload.graduation_year
    if "target_role" in fields:
        user.target_role = payload.target_role.strip() if payload.target_role else None

    if "degree" in fields:
        profile.degree = payload.degree.strip() if payload.degree else None
    if "branch" in fields:
        profile.branch = payload.branch.strip() if payload.branch else None
    if "current_academic_year" in fields:
        profile.current_academic_year = (
            payload.current_academic_year.strip() if payload.current_academic_year else None
        )
    if "cgpa" in fields:
        profile.cgpa = payload.cgpa
    if "target_placement_date" in fields:
        profile.target_placement_date = payload.target_placement_date
    if "opportunity_preference" in fields and payload.opportunity_preference:
        profile.opportunity_preference = payload.opportunity_preference
    if "expected_salary_range" in fields:
        profile.expected_salary_range = (
            payload.expected_salary_range.strip() if payload.expected_salary_range else None
        )

    if "phone" in fields:
        portfolio.phone = payload.phone.strip() if payload.phone else None
    if "location" in fields:
        portfolio.location = payload.location.strip() if payload.location else None
    if "headline" in fields:
        portfolio.headline = payload.headline.strip() if payload.headline else None
    if "github" in fields:
        portfolio.github = payload.github
    if "linkedin" in fields:
        portfolio.linkedin = payload.linkedin
    if "portfolio_url" in fields:
        portfolio.portfolio_url = payload.portfolio_url
    if "achievements" in fields and payload.achievements is not None:
        portfolio.achievements = payload.achievements
    if "external_ai_resume_consent" in fields and payload.external_ai_resume_consent is not None:
        portfolio.external_ai_resume_consent = bool(payload.external_ai_resume_consent)

    db.commit()
    return build_career_overview(db, user)


# ==========================================
# RESUME BUILDER & EXPLICIT SUGGESTION APPROVAL
# ==========================================


def _seed_resume_content_from_student(db: Session, user: User) -> dict[str, Any]:
    """Seeds resume fields ONLY from verified stored records; never invents experience or metrics."""
    profile = get_or_create_student_profile(db, user)
    portfolio = get_or_create_portfolio(db, user.id)
    skills = list(db.scalars(select(Skill).where(Skill.user_id == user.id)).all())
    projects = list(
        db.scalars(
            select(Project)
            .where(Project.user_id == user.id)
            .order_by(Project.included_in_resume.desc(), Project.id.desc())
        ).all()
    )
    certs = list(
        db.scalars(select(Certification).where(Certification.user_id == user.id)).all()
    )

    education: list[dict[str, Any]] = []
    if user.college or profile.degree or profile.branch:
        education.append(
            {
                "institution": user.college or "",
                "degree": profile.degree or "",
                "branch": profile.branch or "",
                "graduation_year": str(user.graduation_year) if user.graduation_year else "",
                "cgpa": str(profile.cgpa) if profile.cgpa is not None else "",
            }
        )

    resume_projects = []
    for p in projects[:5]:
        resume_projects.append(
            {
                "source_project_id": p.id,
                "name": p.name,
                "description": p.detail,
                "tech_stack": list(p.tech_stack or []),
                "highlights": list(p.features or []),
                "verified_metrics": p.verified_metrics or "",
                "github_url": p.github_url or "",
                "live_url": p.live_url or "",
            }
        )

    return {
        "personal": {
            "full_name": user.name or "",
            "email": user.email or "",
            "phone": portfolio.phone or "",
            "location": portfolio.location or "",
            "headline": portfolio.headline or (user.target_role or ""),
        },
        "links": {
            "github": portfolio.github or "",
            "linkedin": portfolio.linkedin or "",
            "portfolio": portfolio.portfolio_url or "",
        },
        "summary": "",
        "education": education,
        "skills": [s.skill_name for s in skills],
        "projects": resume_projects,
        "experience": [],
        "certifications": [{"name": c.name, "issuer": c.issuer} for c in certs],
        "achievements": list(portfolio.achievements or []),
    }


def list_resume_versions(db: Session, user: User) -> list[ResumeBuilderVersion]:
    return list(
        db.scalars(
            select(ResumeBuilderVersion)
            .where(ResumeBuilderVersion.user_id == user.id)
            .order_by(ResumeBuilderVersion.is_primary.desc(), ResumeBuilderVersion.updated_at.desc())
        ).all()
    )


def _get_owned_resume_version(db: Session, version_id: int, user_id: int) -> ResumeBuilderVersion:
    row = db.scalar(
        select(ResumeBuilderVersion).where(
            ResumeBuilderVersion.id == version_id,
            ResumeBuilderVersion.user_id == user_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume version not found.")
    return row


def create_resume_version(
    db: Session,
    user: User,
    payload: ResumeVersionCreateRequest,
) -> ResumeBuilderVersion:
    existing = list_resume_versions(db, user)
    make_primary = payload.is_primary or len(existing) == 0
    if make_primary:
        for item in existing:
            item.is_primary = False

    content = (
        payload.content_json
        if payload.content_json is not None
        else (_seed_resume_content_from_student(db, user) if payload.seed_from_profile else {})
    )
    order = payload.section_order or list(DEFAULT_RESUME_SECTION_ORDER)

    version = ResumeBuilderVersion(
        user_id=user.id,
        version_name=payload.version_name.strip(),
        template_key=payload.template_key,
        target_role=(payload.target_role or user.target_role or "Software Engineer").strip(),
        is_primary=make_primary,
        section_order=order,
        content_json=content,
        pending_suggestions=[],
    )
    db.add(version)
    db.add(
        Activity(
            user_id=user.id,
            activity_type="resume-builder",
            label=f"Created resume version '{version.version_name}'",
        )
    )
    db.commit()
    db.refresh(version)
    return version


def update_resume_version(
    db: Session,
    user: User,
    version_id: int,
    payload: ResumeVersionUpdateRequest,
) -> ResumeBuilderVersion:
    version = _get_owned_resume_version(db, version_id, user.id)
    fields = payload.model_fields_set

    if "version_name" in fields and payload.version_name:
        version.version_name = payload.version_name.strip()
    if "template_key" in fields and payload.template_key:
        version.template_key = payload.template_key
    if "target_role" in fields:
        version.target_role = payload.target_role.strip() if payload.target_role else None
    if "section_order" in fields and payload.section_order is not None:
        valid_sections = set(DEFAULT_RESUME_SECTION_ORDER)
        cleaned_order = [s for s in payload.section_order if s in valid_sections]
        for s in DEFAULT_RESUME_SECTION_ORDER:
            if s not in cleaned_order:
                cleaned_order.append(s)
        version.section_order = cleaned_order
    if "content_json" in fields and payload.content_json is not None:
        version.content_json = payload.content_json
    if "is_primary" in fields and payload.is_primary:
        for other in list_resume_versions(db, user):
            other.is_primary = other.id == version.id

    db.commit()
    db.refresh(version)
    return version


def delete_resume_version(db: Session, user: User, version_id: int) -> None:
    version = _get_owned_resume_version(db, version_id, user.id)
    was_primary = version.is_primary
    db.delete(version)
    db.flush()
    if was_primary:
        remaining = list_resume_versions(db, user)
        if remaining:
            remaining[0].is_primary = True
    db.commit()


def generate_resume_suggestions(
    db: Session,
    user: User,
    version_id: int,
) -> ResumeBuilderVersion:
    """Generates honest, role-specific suggestions requiring explicit student approval before applying."""
    version = _get_owned_resume_version(db, version_id, user.id)
    content = dict(version.content_json or {})
    target_role = resolve_role_key(version.target_role or user.target_role)
    tracked_skills = [s.skill_name for s in db.scalars(select(Skill).where(Skill.user_id == user.id)).all()]
    resume_skills_lower = {str(s).strip().lower() for s in (content.get("skills") or [])}

    suggestions: list[dict[str, Any]] = []

    # 1. Suggest adding student's OWN tracked skills missing from this resume version (never fabricated!)
    unlisted_real_skills = [s for s in tracked_skills if s.strip().lower() not in resume_skills_lower]
    if unlisted_real_skills:
        suggestions.append(
            {
                "id": f"sug-{uuid4().hex[:8]}",
                "section": "skills",
                "title": f"Sync {len(unlisted_real_skills[:6])} tracked skill(s) from your profile",
                "reason": f"These skills are already recorded in your PlacementPath Skills Tracker but not yet listed on '{version.version_name}'.",
                "proposed_change": f"Add to Skills section: {', '.join(unlisted_real_skills[:6])}",
                "status": "pending",
                "requires_student_approval": True,
                "patch": {"type": "append_skills", "skills": unlisted_real_skills[:6]},
            }
        )

    # 2. Suggest concise factual professional summary template ONLY from real stored fields
    if not str(content.get("summary") or "").strip():
        edu_list = content.get("education") or []
        deg = edu_list[0].get("degree") if edu_list else "Computer Science student"
        top_skills = ", ".join((content.get("skills") or tracked_skills)[:4]) or "software development"
        proposed_summary = (
            f"{deg or 'Computer Science student'} targeting {target_role} opportunities with hands-on "
            f"experience in {top_skills}. Focused on clean architecture, problem solving, and reliable delivery."
        )
        suggestions.append(
            {
                "id": f"sug-{uuid4().hex[:8]}",
                "section": "summary",
                "title": "Add a concise role-aligned Professional Summary",
                "reason": "A 2-sentence factual summary helps reviewers immediately connect your degree, skills, and target role.",
                "proposed_change": proposed_summary,
                "status": "pending",
                "requires_student_approval": True,
                "patch": {"type": "set_summary", "summary": proposed_summary},
            }
        )

    # 3. Suggest placing Projects before Experience for student/fresher resumes with no internships yet
    order = list(version.section_order or DEFAULT_RESUME_SECTION_ORDER)
    exp_list = content.get("experience") or []
    if not exp_list and "projects" in order and "experience" in order and order.index("experience") < order.index("projects"):
        reordered = [s for s in order if s != "projects"]
        exp_idx = reordered.index("experience")
        reordered.insert(exp_idx, "projects")
        suggestions.append(
            {
                "id": f"sug-{uuid4().hex[:8]}",
                "section": "section_order",
                "title": "Prioritize Projects above Experience for fresher readability",
                "reason": "When no full-time experience is listed yet, showcasing Projects prominently highlights proof of work.",
                "proposed_change": f"Reorder sections to: {' -> '.join(reordered)}",
                "status": "pending",
                "requires_student_approval": True,
                "patch": {"type": "set_section_order", "section_order": reordered},
            }
        )

    # 4. Advisory-only suggestion if projects lack verified metrics (never fabricates numbers!)
    projects = content.get("projects") or []
    if projects and not any(str(p.get("verified_metrics") or "").strip() for p in projects):
        suggestions.append(
            {
                "id": f"sug-{uuid4().hex[:8]}",
                "section": "projects",
                "title": "Add your own verified metrics to project bullets (manual edit)",
                "reason": "Adding real measured numbers (e.g., automated test count, response latency, endpoints built) makes projects concrete without exaggerating.",
                "proposed_change": "Review your project cards and add only genuine metrics you have measured yourself.",
                "status": "pending",
                "requires_student_approval": True,
                "patch": None,
            }
        )

    version.pending_suggestions = suggestions
    db.commit()
    db.refresh(version)
    return version


def decide_resume_suggestion(
    db: Session,
    user: User,
    version_id: int,
    suggestion_id: str,
    decision: str,
    confirm: bool,
) -> ResumeBuilderVersion:
    version = _get_owned_resume_version(db, version_id, user.id)
    suggestions = list(version.pending_suggestions or [])
    target_idx = next((i for i, s in enumerate(suggestions) if s.get("id") == suggestion_id), None)
    if target_idx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Suggestion not found.")

    item = dict(suggestions[target_idx])
    if decision == "approve":
        if not confirm:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit student confirmation (confirm=true) is required before applying a suggestion to resume content.",
            )
        patch = item.get("patch")
        content = dict(version.content_json or {})
        if isinstance(patch, dict):
            ptype = patch.get("type")
            if ptype == "append_skills":
                cur_skills = list(content.get("skills") or [])
                cur_lower = {str(s).strip().lower() for s in cur_skills}
                for sk in patch.get("skills") or []:
                    if str(sk).strip().lower() not in cur_lower:
                        cur_skills.append(str(sk).strip())
                        cur_lower.add(str(sk).strip().lower())
                content["skills"] = cur_skills
                version.content_json = content
            elif ptype == "set_summary":
                content["summary"] = str(patch.get("summary") or "").strip()
                version.content_json = content
            elif ptype == "set_section_order":
                version.section_order = list(patch.get("section_order") or version.section_order)
        item["status"] = "approved"
    else:
        item["status"] = "dismissed"

    suggestions[target_idx] = item
    version.pending_suggestions = suggestions
    db.commit()
    db.refresh(version)
    return version


# ==========================================
# RESUME & JD MATCHING (DETERMINISTIC + SANITIZED)
# ==========================================


def _extract_meaningful_keywords(text: str, max_items: int = 18) -> list[str]:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", text.lower())
    freq: dict[str, int] = defaultdict(int)
    for tok in tokens:
        clean = tok.strip(".-")
        if len(clean) < 3 or clean in DOMAIN_STOPWORDS:
            continue
        freq[clean] += 1
    ranked = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))
    return [k for k, _ in ranked[:max_items]]


def match_resume_with_jd(
    db: Session,
    user: User,
    payload: ResumeJdMatchRequest,
) -> ResumeJdMatchResponse:
    clean_jd, sanitization_notice = sanitize_untrusted_text(payload.job_description)
    if len(clean_jd) < 20:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Job description must contain at least 20 characters of valid text after sanitization.",
        )

    portfolio = get_or_create_portfolio(db, user.id)
    profile = get_or_create_student_profile(db, user)
    projects = list(db.scalars(select(Project).where(Project.user_id == user.id)).all())
    tracker_skills = [s.skill_name for s in db.scalars(select(Skill).where(Skill.user_id == user.id)).all()]

    resume_text = ""
    source_label = "Career Profile & Skills"
    if payload.resume_version_id is not None:
        version = _get_owned_resume_version(db, payload.resume_version_id, user.id)
        resume_text = resume_content_to_plain_text(version.content_json or {})
        source_label = f"Resume Builder: {version.version_name}"
    elif payload.use_uploaded_pdf and portfolio.resume_path:
        pdf_path = UPLOAD_DIR / portfolio.resume_path
        if pdf_path.is_file():
            extracted, _pages = extract_pdf_text(pdf_path)
            resume_text = extracted
            source_label = f"Uploaded PDF: {portfolio.resume_name}"
    else:
        versions = list_resume_versions(db, user)
        if versions:
            resume_text = resume_content_to_plain_text(versions[0].content_json or {})
            source_label = f"Resume Builder: {versions[0].version_name}"
        elif portfolio.resume_path:
            pdf_path = UPLOAD_DIR / portfolio.resume_path
            if pdf_path.is_file():
                extracted, _pages = extract_pdf_text(pdf_path)
                resume_text = extracted
                source_label = f"Uploaded PDF: {portfolio.resume_name}"

    combined_student_text = "\n".join(
        [
            resume_text,
            " ".join(tracker_skills),
            " ".join(f"{p.name} {p.detail} {' '.join(p.tech_stack or [])}" for p in projects),
        ]
    )

    jd_skills = extract_skills_from_text(clean_jd)
    resolved_role = resolve_role_key(payload.target_role or payload.job_title or user.target_role)
    if not jd_skills:
        # Use role benchmark skills only as transparent fallback if JD had no explicit recognized tech terms
        jd_skills = [str(s) for s in ROLE_SKILL_BENCHMARKS.get(resolved_role, ())[:8]]

    student_skills = set(extract_skills_from_text(combined_student_text))
    student_skills_lower = {s.lower() for s in student_skills} | {s.strip().lower() for s in tracker_skills}

    matched_skills = [s for s in jd_skills if s.lower() in student_skills_lower]
    missing_skills = [s for s in jd_skills if s.lower() not in student_skills_lower]

    skill_score = round((len(matched_skills) / max(1, len(jd_skills))) * 100)

    jd_keywords = _extract_meaningful_keywords(clean_jd, max_items=16)
    student_lower = combined_student_text.lower()
    matched_keywords = [kw for kw in jd_keywords if kw in student_lower]
    missing_keywords = [kw for kw in jd_keywords if kw not in student_lower]
    keyword_score = round((len(matched_keywords) / max(1, len(jd_keywords))) * 100) if jd_keywords else 50

    # Relevant projects matching JD skills/keywords
    relevant_projects: list[dict[str, Any]] = []
    jd_terms = {s.lower() for s in jd_skills} | set(jd_keywords[:10])
    for proj in projects:
        proj_hay = f"{proj.name} {proj.detail} {' '.join(proj.tech_stack or [])} {proj.architecture_overview or ''}".lower()
        hits = [t for t in jd_terms if len(t) >= 2 and t in proj_hay]
        if hits:
            relevant_projects.append(
                {
                    "id": proj.id,
                    "name": proj.name,
                    "matched_terms": sorted(set(hits))[:6],
                    "status": proj.status,
                    "included_in_resume": proj.included_in_resume,
                }
            )
    relevant_projects.sort(key=lambda item: -len(item["matched_terms"]))
    project_score = min(100, len(relevant_projects) * 45 + (15 if projects else 0))

    # Qualification & profile completeness check
    qualification_gaps: list[str] = []
    qual_pts = 100
    if re.search(r"\b(3\+|4\+|5\+)\s*years?\b", clean_jd, re.IGNORECASE):
        qualification_gaps.append(
            "This JD mentions 3+ years of experience; verify whether entry-level or fresher applicants are eligible before investing heavily."
        )
        qual_pts -= 30
    cgpa_match = re.search(r"cgpa[^\d]{0,12}(\d(?:\.\d)?)", clean_jd, re.IGNORECASE)
    if cgpa_match:
        req_cgpa = float(cgpa_match.group(1))
        if profile.cgpa is None:
            qualification_gaps.append(f"JD mentions minimum CGPA ({req_cgpa}); add your CGPA to your Career Profile if eligible.")
            qual_pts -= 10
        elif profile.cgpa < req_cgpa:
            qualification_gaps.append(f"JD mentions CGPA {req_cgpa}, while your recorded CGPA is {profile.cgpa}.")
            qual_pts -= 25
    if not resume_text.strip():
        qualification_gaps.append("No Resume Builder draft or uploaded PDF was found; analysis used only your Skills Tracker and Projects.")
        qual_pts -= 25
    qual_score = max(0, qual_pts)

    overall_score = round(
        0.45 * skill_score + 0.20 * keyword_score + 0.20 * project_score + 0.15 * qual_score
    )

    recommendations: list[str] = []
    if missing_skills:
        recommendations.append(
            f"Do not add unlearned skills to your resume; instead build hands-on competence in {', '.join(missing_skills[:4])} first."
        )
    if relevant_projects:
        top_p = relevant_projects[0]["name"]
        recommendations.append(
            f"Highlight your '{top_p}' project prominently — it directly aligns with {', '.join(relevant_projects[0]['matched_terms'][:3])}."
        )
    else:
        recommendations.append(
            "Link or document a project using this role's core stack in Projects & Portfolio to give recruiters concrete evidence."
        )
    if missing_keywords:
        recommendations.append(
            f"Where genuinely applicable to your real work, use clearer domain terms such as: {', '.join(missing_keywords[:5])}."
        )

    prep_priorities: list[dict[str, str]] = []
    for sk in missing_skills[:4]:
        prep_priorities.append(
            {
                "skill": sk,
                "action": f"Add '{sk}' to Skills Tracker and schedule focused practice in My Preparation.",
                "target_page": "My Preparation",
            }
        )

    return ResumeJdMatchResponse(
        source_label=source_label,
        overall_score=overall_score,
        score_breakdown={
            "skill_overlap": skill_score,
            "keyword_alignment": keyword_score,
            "project_alignment": project_score,
            "qualification_fit": qual_score,
        },
        formula_explanation=(
            "Overall Match = 45% Skill Overlap + 20% Domain Keyword Alignment + "
            "20% Relevant Project Alignment + 15% Qualification & Resume Completeness."
        ),
        honesty_disclaimer=JD_HONESTY_DISCLAIMER,
        sanitization_notice=sanitization_notice,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        relevant_projects=relevant_projects[:4],
        matched_keywords=matched_keywords[:12],
        missing_keywords=missing_keywords[:12],
        qualification_gaps=qualification_gaps,
        improvement_recommendations=recommendations,
        preparation_priorities=prep_priorities,
        engine_source="deterministic_matcher",
    )


# ==========================================
# PROJECT WORKSPACE & ADD TO RESUME
# ==========================================


def _project_interview_guidance(project: Project) -> list[str]:
    tips: list[str] = []
    if not project.architecture_overview:
        tips.append("Add a 3-sentence Architecture Overview (client -> API -> DB) so you can whiteboard it smoothly in interviews.")
    if not project.challenges:
        tips.append("Document 1 real technical challenge or bug you solved—interviewers ask this in almost every project deep dive.")
    if not project.verified_metrics:
        tips.append("Record only genuine, measured metrics (e.g., test count, response time, dataset size) rather than vague adjectives.")
    if not project.github_url:
        tips.append("Attach your GitHub repository URL with a clear README, setup steps, and screenshots.")
    if not tips:
        tips.append("Strong documentation! Rehearse a 90-second architecture walkthrough and 1 design trade-off in Interview Preparation.")
    return tips


def build_project_workspace(db: Session, user: User) -> ProjectWorkspaceResponse:
    projects = list(
        db.scalars(
            select(Project).where(Project.user_id == user.id).order_by(Project.id.desc())
        ).all()
    )
    imported_milestone_ids = {p.source_milestone_id for p in projects if p.source_milestone_id is not None}
    milestones = list(
        db.scalars(
            select(DevelopmentMilestone)
            .where(DevelopmentMilestone.user_id == user.id)
            .order_by(DevelopmentMilestone.status.asc(), DevelopmentMilestone.id.desc())
        ).all()
    )
    unimported = [
        {
            "id": m.id,
            "topic_slug": m.topic_slug,
            "project_name": m.project_name,
            "milestone_title": m.milestone_title,
            "description": m.notes,
            "repo_url": m.repository_url,
            "completed": m.status == "completed",
        }
        for m in milestones
        if m.id not in imported_milestone_ids
    ]
    versions = list_resume_versions(db, user)

    return ProjectWorkspaceResponse(
        projects=[
            {
                "id": p.id,
                "name": p.name,
                "detail": p.detail,
                "tech_stack": list(p.tech_stack or []),
                "github_url": p.github_url,
                "live_url": p.live_url,
                "status": p.status,
                "contributions": p.contributions,
                "features": list(p.features or []),
                "challenges": p.challenges,
                "architecture_overview": p.architecture_overview,
                "verified_metrics": p.verified_metrics,
                "included_in_resume": p.included_in_resume,
                "source_milestone_id": p.source_milestone_id,
                "documentation_guidance": _project_interview_guidance(p),
                "created_at": p.created_at.isoformat(),
            }
            for p in projects
        ],
        unimported_milestones=unimported,
        resume_versions=[
            {"id": v.id, "version_name": v.version_name, "is_primary": v.is_primary}
            for v in versions
        ],
    )


def import_milestone_to_project(db: Session, user: User, milestone_id: int) -> Project:
    milestone = db.scalar(
        select(DevelopmentMilestone).where(
            DevelopmentMilestone.id == milestone_id,
            DevelopmentMilestone.user_id == user.id,
        )
    )
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Development milestone not found.")

    existing = db.scalar(
        select(Project).where(
            Project.user_id == user.id,
            Project.source_milestone_id == milestone.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This development milestone has already been imported into your Portfolio Projects.",
        )

    project = Project(
        user_id=user.id,
        name=milestone.project_name.strip(),
        detail=(milestone.notes or milestone.milestone_title).strip(),
        github_url=milestone.repository_url,
        status="Completed" if milestone.status == "completed" else "In Progress",
        features=[milestone.milestone_title.strip()],
        source_milestone_id=milestone.id,
    )
    db.add(project)
    db.add(
        Activity(
            user_id=user.id,
            activity_type="portfolio",
            label=f"Imported Development milestone '{milestone.project_name}' into Portfolio",
        )
    )
    db.commit()
    db.refresh(project)
    return project


def add_project_to_resume_version(
    db: Session,
    user: User,
    project_id: int,
    resume_version_id: int,
    confirm: bool,
) -> ResumeBuilderVersion:
    if not confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student confirmation (confirm=true) is required before adding a project to a resume version.",
        )
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == user.id)
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    version = _get_owned_resume_version(db, resume_version_id, user.id)
    content = dict(version.content_json or {})
    resume_projects = list(content.get("projects") or [])
    entry = {
        "source_project_id": project.id,
        "name": project.name,
        "description": project.detail,
        "tech_stack": list(project.tech_stack or []),
        "highlights": list(project.features or []),
        "verified_metrics": project.verified_metrics or "",
        "github_url": project.github_url or "",
        "live_url": project.live_url or "",
    }
    replaced = False
    for idx, existing in enumerate(resume_projects):
        if existing.get("source_project_id") == project.id or str(existing.get("name", "")).lower() == project.name.lower():
            resume_projects[idx] = entry
            replaced = True
            break
    if not replaced:
        resume_projects.insert(0, entry)

    content["projects"] = resume_projects
    version.content_json = content
    project.included_in_resume = True
    db.commit()
    db.refresh(version)
    return version


# ==========================================
# INTERVIEW PREPARATION STUDIO
# ==========================================


def build_interview_studio(db: Session, user: User, category: str | None = None) -> InterviewStudioResponse:
    attempts = list(
        db.scalars(
            select(InterviewQuestionAttempt)
            .where(InterviewQuestionAttempt.user_id == user.id)
            .order_by(InterviewQuestionAttempt.created_at.desc(), InterviewQuestionAttempt.id.desc())
        ).all()
    )
    latest_by_key: dict[str, InterviewQuestionAttempt] = {}
    counts_by_key: dict[str, int] = defaultdict(int)
    for att in attempts:
        counts_by_key[att.question_key] += 1
        if att.question_key not in latest_by_key:
            latest_by_key[att.question_key] = att

    studio_categories = [c for c in INTERVIEW_CATEGORIES if c not in ("Mixed", "Behavioral & HR")]
    selected_questions = [
        q
        for q in INTERVIEW_QUESTION_BANK
        if not category or category == "All" or q.category == category or (category in ("HR", "Behavioral") and q.category == "Behavioral & HR")
    ]

    questions_payload = []
    for q in selected_questions:
        last = latest_by_key.get(q.key)
        questions_payload.append(
            {
                "key": q.key,
                "category": q.category,
                "difficulty": q.difficulty,
                "question": q.question,
                "expected_concepts": [c.label for c in q.concepts],
                "reference_answer": q.reference_answer,
                "attempts_count": counts_by_key.get(q.key, 0),
                "last_score": last.score if last else None,
                "last_confidence": last.confidence_level if last else None,
                "needs_reattempt": last.needs_reattempt if last else False,
            }
        )

    weak_queue = [
        {
            "question_key": att.question_key,
            "category": att.category,
            "difficulty": att.difficulty,
            "question_text": att.question_text,
            "last_score": att.score,
            "confidence_level": att.confidence_level,
            "attempt_number": att.attempt_number,
            "improvement_notes": att.improvement_notes,
            "missed_concepts": list(att.missed_concepts or []),
        }
        for att in latest_by_key.values()
        if att.needs_reattempt or att.confidence_level <= 2 or (att.score is not None and att.score < 65)
    ]

    cat_totals: dict[str, int] = defaultdict(int)
    for q in INTERVIEW_QUESTION_BANK:
        cat_totals[q.category] += 1
    cat_practised: dict[str, list[int]] = defaultdict(list)
    for qkey, att in latest_by_key.items():
        cat_practised[att.category].append(att.score if att.score is not None else 0)

    cat_progress = [
        {
            "category": cat,
            "total_questions": total,
            "practised_questions": len(cat_practised.get(cat, [])),
            "avg_score": (
                round(sum(cat_practised[cat]) / len(cat_practised[cat]))
                if cat_practised.get(cat)
                else None
            ),
        }
        for cat, total in cat_totals.items()
    ]

    comm_count = len(
        db.scalars(select(CommunicationSession).where(CommunicationSession.user_id == user.id)).all()
    )

    return InterviewStudioResponse(
        categories=["All"] + studio_categories,
        questions=questions_payload,
        recent_attempts=[
            {
                "id": a.id,
                "question_key": a.question_key,
                "category": a.category,
                "difficulty": a.difficulty,
                "question_text": a.question_text,
                "written_answer": a.written_answer,
                "confidence_level": a.confidence_level,
                "improvement_notes": a.improvement_notes,
                "needs_reattempt": a.needs_reattempt,
                "attempt_number": a.attempt_number,
                "score": a.score,
                "matched_concepts": list(a.matched_concepts or []),
                "missed_concepts": list(a.missed_concepts or []),
                "created_at": a.created_at.isoformat(),
            }
            for a in attempts[:20]
        ],
        weak_reattempt_queue=weak_queue,
        category_progress=cat_progress,
        communication_sessions_count=comm_count,
        honesty_disclaimer=INTERVIEW_STUDIO_DISCLAIMER,
    )


def record_interview_practice_attempt(
    db: Session,
    user: User,
    payload: InterviewPracticeAttemptRequest,
) -> InterviewPracticeAttemptResponse:
    q = QUESTION_BY_KEY.get(payload.question_key)
    if q is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview question not found in curated studio bank.",
        )

    prev_attempts = list(
        db.scalars(
            select(InterviewQuestionAttempt).where(
                InterviewQuestionAttempt.user_id == user.id,
                InterviewQuestionAttempt.question_key == q.key,
            )
        ).all()
    )
    attempt_number = len(prev_attempts) + 1
    eval_result = evaluate_interview_answer(q, payload.written_answer)
    score = int(eval_result["score"])
    auto_reattempt = payload.needs_reattempt or payload.confidence_level <= 2 or score < 60

    attempt = InterviewQuestionAttempt(
        user_id=user.id,
        question_key=q.key,
        category=q.category,
        difficulty=q.difficulty,
        question_text=q.question,
        written_answer=payload.written_answer.strip(),
        confidence_level=payload.confidence_level,
        improvement_notes=payload.improvement_notes.strip() if payload.improvement_notes else None,
        needs_reattempt=auto_reattempt,
        attempt_number=attempt_number,
        score=score,
        matched_concepts=list(eval_result["matched_concepts"]),
        missed_concepts=list(eval_result["missed_concepts"]),
    )
    db.add(attempt)
    db.add(
        Activity(
            user_id=user.id,
            activity_type="interview-practice",
            label=f"Practised {q.category} interview question (Attempt #{attempt_number}, {score}/100)",
        )
    )
    db.commit()
    db.refresh(attempt)

    return InterviewPracticeAttemptResponse(
        id=attempt.id,
        question_key=attempt.question_key,
        category=attempt.category,
        difficulty=attempt.difficulty,
        question_text=attempt.question_text,
        written_answer=attempt.written_answer,
        confidence_level=attempt.confidence_level,
        improvement_notes=attempt.improvement_notes,
        needs_reattempt=attempt.needs_reattempt,
        attempt_number=attempt.attempt_number,
        score=attempt.score,
        matched_concepts=list(attempt.matched_concepts or []),
        missed_concepts=list(attempt.missed_concepts or []),
        reference_answer=q.reference_answer,
        feedback=str(eval_result["feedback"]),
        improvement_tips=list(eval_result["improvement_tips"]),
        created_at=attempt.created_at,
    )


# ==========================================
# COMPANY-SPECIFIC PREPARATION PLANNER
# ==========================================


def list_company_prep_plans(db: Session, user: User) -> list[CompanyPrepPlan]:
    return list(
        db.scalars(
            select(CompanyPrepPlan)
            .where(CompanyPrepPlan.user_id == user.id)
            .order_by(CompanyPrepPlan.updated_at.desc(), CompanyPrepPlan.id.desc())
        ).all()
    )


def create_company_prep_plan(
    db: Session,
    user: User,
    payload: CompanyPrepCreateRequest,
) -> CompanyPrepPlan:
    company_name = payload.company_name.strip()
    role_title = payload.role_title.strip()
    jd_source = payload.job_description or ""
    target_date = payload.target_date

    if payload.application_id is not None:
        app = db.scalar(
            select(Application).where(
                Application.id == payload.application_id,
                Application.user_id == user.id,
            )
        )
        if app is None:
            raise HTTPException(status_code=404, detail="Linked application not found.")
        if not jd_source and app.job_description:
            jd_source = app.job_description
        if target_date is None:
            target_date = app.interview_date.date() if app.interview_date else app.deadline

    if payload.opportunity_id is not None:
        opp = db.scalar(select(JobOpportunity).where(JobOpportunity.id == payload.opportunity_id))
        if opp is None or (opp.owner_user_id is not None and opp.owner_user_id != user.id):
            raise HTTPException(status_code=404, detail="Linked opportunity not found.")
        if not jd_source:
            jd_source = f"{opp.description or ''} Required skills: {', '.join(opp.required_skills or [])}"
        if target_date is None and opp.application_deadline:
            target_date = opp.application_deadline

    clean_jd, sanitization_notice = sanitize_untrusted_text(jd_source)
    profile = get_or_create_student_profile(db, user)
    tracker_skills = [s.skill_name for s in db.scalars(select(Skill).where(Skill.user_id == user.id)).all()]
    student_skills_lower = {s.strip().lower() for s in tracker_skills}
    projects = list(db.scalars(select(Project).where(Project.user_id == user.id)).all())
    interviews = build_interview_analytics(db, user)

    resolved_role = resolve_role_key(role_title or user.target_role)
    jd_skills = extract_skills_from_text(clean_jd) if clean_jd else []
    if not jd_skills:
        jd_skills = [str(s) for s in ROLE_SKILL_BENCHMARKS.get(resolved_role, ())[:8]]

    matched_skills = [s for s in jd_skills if s.lower() in student_skills_lower]
    missing_skills = [s for s in jd_skills if s.lower() not in student_skills_lower]

    # Pick verified DSA & Core CS topics from PlacementPath's real Phase 4 curriculum
    dsa_track = TRACKS_BY_SLUG.get("dsa")
    core_cs_track = TRACKS_BY_SLUG.get("core_cs")

    priority_dsa_slugs = ["dsa-arrays", "dsa-strings", "dsa-hashing", "dsa-binary-search", "dsa-trees-bst", "dsa-graphs"]
    if "frontend" in role_title.lower():
        priority_dsa_slugs = ["dsa-arrays", "dsa-strings", "dsa-hashing", "dsa-two-pointers", "dsa-trees-bst"]
    elif "data" in role_title.lower() or "ml" in role_title.lower():
        priority_dsa_slugs = ["dsa-arrays", "dsa-hashing", "dsa-sorting", "dsa-heaps", "dsa-dp"]

    recommended_dsa = []
    if dsa_track:
        for slug in priority_dsa_slugs[:4]:
            topic = TOPICS_BY_SLUG.get(slug)
            if topic:
                recommended_dsa.append(
                    {
                        "slug": topic.slug,
                        "title": topic.title,
                        "resource_title": topic.resources[0].title if topic.resources else topic.title,
                        "resource_url": topic.resources[0].url if topic.resources else None,
                    }
                )

    recommended_core_cs = []
    if core_cs_track:
        for topic in core_cs_track.topics[:3]:
            recommended_core_cs.append(
                {
                    "slug": topic.slug,
                    "title": topic.title,
                    "resource_title": topic.resources[0].title if topic.resources else topic.title,
                    "resource_url": topic.resources[0].url if topic.resources else None,
                }
            )

    relevant_projects = [
        {
            "id": p.id,
            "name": p.name,
            "tech_stack": list(p.tech_stack or []),
            "talking_point": (
                p.architecture_overview
                or p.contributions
                or p.detail[:180]
            ),
        }
        for p in projects[:3]
    ]

    days_available = (
        max(1, (target_date - date.today()).days)
        if target_date and target_date >= date.today()
        else 14
    )
    daily_mins = profile.daily_study_minutes or 90
    total_hours = round((days_available * daily_mins) / 60, 1)

    interview_focus = []
    if interviews.weakest_category:
        interview_focus.append(
            f"Prioritize weak mock interview category: {interviews.weakest_category}."
        )
    interview_focus.append(
        f"Practise 1 Project-Based architecture walkthrough + 2 role-aligned technical questions for {resolved_role}."
    )

    plan_json = {
        "source_classification": (
            "JD-Derived Role Preparation + Verified Curriculum (No Fabricated Company Patterns)"
            if clean_jd
            else "Role-Based General Preparation (No Job Description Pasted)"
        ),
        "honesty_disclaimer": COMPANY_PREP_DISCLAIMER,
        "sanitization_notice": sanitization_notice,
        "days_until_target": days_available,
        "daily_study_minutes": daily_mins,
        "estimated_total_hours": total_hours,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "recommended_dsa_topics": recommended_dsa,
        "recommended_core_cs": recommended_core_cs,
        "projects_to_highlight": relevant_projects,
        "interview_focus": interview_focus,
    }

    plan = CompanyPrepPlan(
        user_id=user.id,
        company_name=company_name,
        role_title=role_title,
        application_id=payload.application_id,
        opportunity_id=payload.opportunity_id,
        job_description=clean_jd or None,
        target_date=target_date,
        plan_json=plan_json,
    )
    db.add(plan)
    db.add(
        Activity(
            user_id=user.id,
            activity_type="company-prep",
            label=f"Created preparation plan for {company_name} ({role_title})",
        )
    )
    db.commit()
    db.refresh(plan)
    return plan


def delete_company_prep_plan(db: Session, user: User, plan_id: int) -> None:
    plan = db.scalar(
        select(CompanyPrepPlan).where(
            CompanyPrepPlan.id == plan_id,
            CompanyPrepPlan.user_id == user.id,
        )
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="Company preparation plan not found.")
    db.delete(plan)
    db.commit()
