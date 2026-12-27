from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import re

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.job_opportunity import JobOpportunity, SavedOpportunity
from app.models.resume_analysis import ResumeAnalysis
from app.models.skill import Skill
from app.models.user import User
from app.schemas.job_opportunity import (
    JobCompatibilityBreakdown,
    JobDiscoveryResponse,
    JobImportRequest,
    JobOpportunityResponse,
    JobSyncResponse,
)
from app.services.ai_assistant_service import resolve_role_key
from app.services.job_provider_service import (
    JobProviderError,
    NormalizedJobListing,
    get_enabled_feed_providers,
    get_job_providers_status,
)
from app.services.resume_analyzer_service import extract_skills_from_text


SCORING_NOTE = (
    "Job compatibility is calculated deterministically from your real Skills Tracker, latest Resume Analysis, "
    "and Target Role: 60% Skill Overlap + 25% Role Alignment + 15% Fresher/India Eligibility Fit."
)

ROLE_FILTER_KEYWORDS: dict[str, tuple[str, ...]] = {
    "software developer": ("software", "sde", "developer", "engineer", "programmer", "intern"),
    "backend developer": ("backend", "back-end", "api", "python", "java", "node", "fastapi", "django", "spring", "golang", "sql", "server"),
    "frontend developer": ("frontend", "front-end", "react", "javascript", "typescript", "css", "vue", "angular", "ui", "web"),
    "full stack developer": ("full stack", "full-stack", "fullstack", "react", "node", "python", "web", "software"),
    "data analyst": ("data", "analyst", "analytics", "sql", "python", "bi", "tableau", "power bi", "excel"),
    "machine learning engineer": ("machine learning", "ml", "ai", "deep learning", "nlp", "data science", "pytorch", "tensorflow"),
}


def _matches_role_filter(opp: JobOpportunity, role_filter_lower: str) -> bool:
    haystack = " ".join([
        opp.title,
        opp.description or "",
        " ".join(opp.required_skills or []),
    ]).lower()
    keywords = ROLE_FILTER_KEYWORDS.get(role_filter_lower)
    if keywords:
        return any(kw in haystack for kw in keywords)
    tokens = [tok for tok in re.findall(r"[a-z0-9]+", role_filter_lower) if len(tok) >= 2]
    return bool(tokens) and any(tok in haystack for tok in tokens)


def compute_dedup_hash(
    owner_user_id: int | None,
    company_name: str,
    title: str,
    apply_url: str,
) -> str:
    normalized = "|".join([
        str(owner_user_id or 0),
        re.sub(r"\s+", " ", company_name.strip().lower()),
        re.sub(r"\s+", " ", title.strip().lower()),
        apply_url.strip().rstrip("/").lower(),
    ])
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _gather_student_skill_profile(db: Session, user: User) -> tuple[set[str], bool]:
    """Combines canonical skills from Skills Tracker + latest Resume Analysis."""
    tracker_skills = db.scalars(
        select(Skill).where(Skill.user_id == user.id)
    ).all()
    raw_tracker_text = " ".join(s.skill_name for s in tracker_skills)
    canonical_skills = set(extract_skills_from_text(raw_tracker_text))
    for s in tracker_skills:
        cleaned = s.skill_name.strip()
        if cleaned:
            canonical_skills.add(cleaned)

    latest_resume = db.scalar(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.user_id == user.id)
        .order_by(ResumeAnalysis.version_number.desc(), ResumeAnalysis.id.desc())
        .limit(1)
    )
    resume_used = False
    if latest_resume and latest_resume.extracted_skills:
        resume_used = True
        canonical_skills.update(str(s) for s in latest_resume.extracted_skills)

    return canonical_skills, resume_used


def _score_opportunity(
    opp: JobOpportunity,
    target_role: str,
    student_skills: set[str],
) -> tuple[int, JobCompatibilityBreakdown, list[str], list[str]]:
    student_lower = {s.strip().lower() for s in student_skills}
    req_skills = list(opp.required_skills or [])

    matched: list[str] = []
    missing: list[str] = []
    for req in req_skills:
        req_l = req.strip().lower()
        if req_l in student_lower or any(
            (len(req_l) >= 3 and (req_l in st or st in req_l))
            for st in student_lower
        ):
            matched.append(req)
        else:
            missing.append(req)

    if req_skills:
        skill_score = round((len(matched) / len(req_skills)) * 100)
    else:
        # Neutral baseline when source listing didn't specify explicit technical tags
        skill_score = 50 if student_skills else 35

    # Role alignment (25%)
    role_tokens = [
        tok
        for tok in re.findall(r"[a-z]+", target_role.lower())
        if tok not in ("developer", "engineer") and len(tok) >= 2
    ]
    title_desc = f"{opp.title} {opp.description or ''}".lower()
    if target_role.lower() in title_desc:
        role_score = 100
    elif role_tokens and any(tok in title_desc for tok in role_tokens):
        role_score = 80
    elif any(kw in title_desc for kw in ("software", "sde", "developer", "engineer", "intern")):
        role_score = 65
    else:
        role_score = 35

    # Fresher & India eligibility fit (15%)
    elig = 0
    if opp.experience_level in ("Internship", "Fresher", "Entry-Level (0-2 yrs)"):
        elig += 60
    else:
        elig += 35

    loc_country = f"{opp.location} {opp.country}".lower()
    if "india" in loc_country or opp.work_mode == "Remote":
        elig += 40
    else:
        elig += 15
    eligibility_score = min(100, elig)

    overall = round(0.60 * skill_score + 0.25 * role_score + 0.15 * eligibility_score)
    explanation = (
        f"Skills {skill_score}% (60% wt) · Role {role_score}% (25% wt) · "
        f"India/Fresher Fit {eligibility_score}% (15% wt)"
    )

    return (
        overall,
        JobCompatibilityBreakdown(
            skill_score=skill_score,
            role_score=role_score,
            eligibility_score=eligibility_score,
            explanation=explanation,
        ),
        matched,
        missing,
    )


def sync_public_job_feeds(db: Session) -> JobSyncResponse:
    providers = get_enabled_feed_providers()
    now = datetime.now(timezone.utc)

    attempted: list[str] = []
    succeeded: list[str] = []
    errors: list[str] = []
    fetched = 0
    added = 0
    duplicates_skipped = 0

    existing_hashes = set(
        db.scalars(
            select(JobOpportunity.dedup_hash).where(
                JobOpportunity.owner_user_id.is_(None)
            )
        ).all()
    )

    for provider in providers:
        attempted.append(provider.name)
        try:
            listings: list[NormalizedJobListing] = provider.fetch_listings(limit=15)
            succeeded.append(provider.name)
        except JobProviderError as exc:
            errors.append(f"{provider.name}: {exc}")
            continue

        fetched += len(listings)
        for item in listings:
            d_hash = compute_dedup_hash(
                owner_user_id=None,
                company_name=item.company_name,
                title=item.title,
                apply_url=item.apply_url,
            )
            if d_hash in existing_hashes:
                duplicates_skipped += 1
                continue

            existing_hashes.add(d_hash)
            db.add(
                JobOpportunity(
                    owner_user_id=None,
                    dedup_hash=d_hash,
                    title=item.title,
                    company_name=item.company_name,
                    location=item.location,
                    country=item.country,
                    opportunity_type=item.opportunity_type,
                    experience_level=item.experience_level,
                    work_mode=item.work_mode,
                    compensation_text=item.compensation_text,
                    required_skills=item.required_skills,
                    description=item.description,
                    apply_url=item.apply_url,
                    application_deadline=None,
                    source_name=item.source_name,
                    source_url=item.source_url,
                    external_id=item.external_id,
                    posted_at=item.posted_at,
                    last_synced_at=now,
                    is_active=True,
                )
            )
            added += 1

    db.commit()

    message = (
        f"Synced {len(succeeded)}/{len(attempted)} public feed(s): "
        f"added {added} new listing(s), skipped {duplicates_skipped} duplicate(s)."
    )
    return JobSyncResponse(
        providers_attempted=attempted,
        providers_succeeded=succeeded,
        provider_errors=errors,
        fetched_count=fetched,
        added_count=added,
        duplicates_skipped=duplicates_skipped,
        synced_at=now,
        message=message,
    )


def import_manual_opportunity(
    db: Session,
    user: User,
    payload: JobImportRequest,
) -> tuple[JobOpportunity, bool]:
    apply_url_str = str(payload.apply_url)
    d_hash = compute_dedup_hash(
        owner_user_id=user.id,
        company_name=payload.company_name,
        title=payload.title,
        apply_url=apply_url_str,
    )

    existing = db.scalar(
        select(JobOpportunity).where(
            JobOpportunity.owner_user_id == user.id,
            JobOpportunity.dedup_hash == d_hash,
        )
    )
    if existing is not None:
        return existing, True

    # Keep explicit skills and append non-overlapping skills extracted from description
    merged_skills: list[str] = []
    seen_lower: list[str] = []
    for raw in payload.required_skills:
        cleaned = raw.strip()
        if cleaned and cleaned.lower() not in seen_lower:
            merged_skills.append(cleaned)
            seen_lower.append(cleaned.lower())

    if payload.description or not merged_skills:
        extracted = extract_skills_from_text(
            f"{payload.title} {payload.description or ''}"
        )
        for ext in extracted:
            ext_l = ext.lower()
            if not any(
                ext_l == existing or existing in ext_l or ext_l in existing
                for existing in seen_lower
            ):
                merged_skills.append(ext)
                seen_lower.append(ext_l)
    merged_skills = merged_skills[:15]

    now = datetime.now(timezone.utc)
    opp = JobOpportunity(
        owner_user_id=user.id,
        dedup_hash=d_hash,
        title=payload.title,
        company_name=payload.company_name,
        location=payload.location,
        country=payload.country,
        opportunity_type=payload.opportunity_type,
        experience_level=payload.experience_level,
        work_mode=payload.work_mode,
        compensation_text=payload.compensation_text or None,
        required_skills=merged_skills,
        description=payload.description or None,
        apply_url=apply_url_str,
        application_deadline=payload.application_deadline,
        source_name=payload.source_name,
        source_url=apply_url_str,
        posted_at=now,
        last_synced_at=now,
        is_active=True,
    )
    db.add(opp)
    db.flush()
    return opp, False


def discover_opportunities(
    db: Session,
    user: User,
    q: str | None = None,
    role: str | None = None,
    location: str | None = None,
    experience_level: str | None = None,
    work_mode: str | None = None,
    opportunity_type: str | None = None,
    skill: str | None = None,
    has_compensation: bool = False,
    saved_only: bool = False,
    include_expired: bool = False,
    source: str | None = None,
    graduation_year: int | None = None,
) -> JobDiscoveryResponse:
    today = date.today()
    target_role = resolve_role_key(role or user.target_role)
    student_skills, resume_used = _gather_student_skill_profile(db, user)

    # Visible listings: shared public-feed listings (owner_user_id IS NULL) + user's own manual imports
    all_visible = list(
        db.scalars(
            select(JobOpportunity)
            .where(
                JobOpportunity.is_active.is_(True),
                or_(
                    JobOpportunity.owner_user_id.is_(None),
                    JobOpportunity.owner_user_id == user.id,
                ),
            )
            .order_by(JobOpportunity.last_synced_at.desc(), JobOpportunity.id.desc())
            .limit(200)
        ).all()
    )

    saved_rows = list(
        db.scalars(
            select(SavedOpportunity).where(SavedOpportunity.user_id == user.id)
        ).all()
    )
    saved_by_opp_id = {row.opportunity_id: row for row in saved_rows}

    # Detect existing entries in Job Application Tracker by (company, role) or job_link
    user_apps = list(
        db.scalars(
            select(Application).where(Application.user_id == user.id)
        ).all()
    )
    app_by_url = {
        a.job_link.strip().rstrip("/").lower(): a.id
        for a in user_apps
        if a.job_link
    }
    app_by_pair = {
        (a.company_name.strip().lower(), a.job_role.strip().lower()): a.id
        for a in user_apps
    }

    last_feed_sync = db.scalar(
        select(func.max(JobOpportunity.last_synced_at)).where(
            JobOpportunity.owner_user_id.is_(None)
        )
    )

    query_lower = (q or "").strip().lower()
    loc_lower = (location or "").strip().lower()
    skill_lower = (skill or "").strip().lower()
    role_filter_lower = (role or "").strip().lower()
    source_lower = (source or "").strip().lower()

    expired_hidden = 0
    matched_items: list[JobOpportunityResponse] = []

    for opp in all_visible:
        is_expired = (
            opp.application_deadline is not None and opp.application_deadline < today
        )
        days_until = (
            (opp.application_deadline - today).days
            if opp.application_deadline is not None
            else None
        )

        if is_expired and not include_expired:
            expired_hidden += 1
            continue

        saved_row = saved_by_opp_id.get(opp.id)
        is_saved = saved_row is not None
        if saved_only and not is_saved:
            continue

        if experience_level and experience_level != "All" and opp.experience_level != experience_level:
            continue
        if work_mode and work_mode != "All" and opp.work_mode != work_mode:
            continue
        if opportunity_type and opportunity_type != "All" and opp.opportunity_type != opportunity_type:
            continue
        if has_compensation and not opp.compensation_text:
            continue
        if source_lower and source_lower != "all" and source_lower not in (opp.source_name or "").lower():
            continue
        if graduation_year is not None:
            grad_hay = f"{opp.title} {opp.description or ''} {opp.experience_level}".lower()
            mentions_year = re.findall(r"\b(202\d|203\d)\b", grad_hay)
            if mentions_year and str(graduation_year) not in mentions_year:
                continue
        if loc_lower and loc_lower not in f"{opp.location} {opp.country}".lower():
            continue
        if skill_lower and not any(
            skill_lower in s.lower() for s in (opp.required_skills or [])
        ):
            continue
        if role_filter_lower and role_filter_lower != "all":
            if not _matches_role_filter(opp, role_filter_lower):
                continue
        if query_lower:
            haystack = " ".join([
                opp.title,
                opp.company_name,
                opp.location,
                opp.source_name,
                " ".join(opp.required_skills or []),
                opp.description or "",
            ]).lower()
            if query_lower not in haystack:
                continue

        score, breakdown, matched_skills, missing_skills = _score_opportunity(
            opp=opp,
            target_role=target_role,
            student_skills=student_skills,
        )

        tracked_app_id = (
            saved_row.linked_application_id
            if saved_row and saved_row.linked_application_id
            else app_by_url.get(opp.apply_url.strip().rstrip("/").lower())
            or app_by_pair.get((opp.company_name.strip().lower(), opp.title.strip().lower()))
        )

        matched_items.append(
            JobOpportunityResponse(
                id=opp.id,
                is_manual_import=opp.owner_user_id == user.id,
                title=opp.title,
                company_name=opp.company_name,
                location=opp.location,
                country=opp.country,
                opportunity_type=opp.opportunity_type,
                experience_level=opp.experience_level,
                work_mode=opp.work_mode,
                compensation_text=opp.compensation_text,
                required_skills=list(opp.required_skills or []),
                description=opp.description,
                apply_url=opp.apply_url,
                application_deadline=opp.application_deadline,
                is_expired=is_expired,
                days_until_deadline=days_until,
                source_name=opp.source_name,
                source_url=opp.source_url,
                posted_at=opp.posted_at,
                last_synced_at=opp.last_synced_at,
                compatibility_score=score,
                compatibility_breakdown=breakdown,
                matched_skills=matched_skills,
                missing_skills=missing_skills,
                is_saved=is_saved,
                tracked_application_id=tracked_app_id,
            )
        )

    # Sort highest compatibility first, non-expired before expired
    matched_items.sort(
        key=lambda item: (1 if item.is_expired else 0, -item.compatibility_score, -item.id)
    )

    return JobDiscoveryResponse(
        target_role=target_role,
        student_skills_count=len(student_skills),
        resume_skills_used=resume_used,
        total_matching=len(matched_items),
        saved_count=len(saved_rows),
        expired_hidden_count=expired_hidden,
        last_feed_sync_at=last_feed_sync,
        providers=get_job_providers_status(),
        opportunities=matched_items,
        scoring_note=SCORING_NOTE,
    )


def score_and_serialize_opportunity(
    db: Session,
    user: User,
    opp: JobOpportunity,
    target_role: str | None = None,
) -> JobOpportunityResponse:
    today = date.today()
    resolved_role = resolve_role_key(target_role or user.target_role)
    student_skills, _ = _gather_student_skill_profile(db, user)
    score, breakdown, matched_skills, missing_skills = _score_opportunity(
        opp=opp,
        target_role=resolved_role,
        student_skills=student_skills,
    )

    saved_row = db.scalar(
        select(SavedOpportunity).where(
            SavedOpportunity.user_id == user.id,
            SavedOpportunity.opportunity_id == opp.id,
        )
    )
    is_expired = (
        opp.application_deadline is not None and opp.application_deadline < today
    )
    days_until = (
        (opp.application_deadline - today).days
        if opp.application_deadline is not None
        else None
    )

    return JobOpportunityResponse(
        id=opp.id,
        is_manual_import=opp.owner_user_id == user.id,
        title=opp.title,
        company_name=opp.company_name,
        location=opp.location,
        country=opp.country,
        opportunity_type=opp.opportunity_type,
        experience_level=opp.experience_level,
        work_mode=opp.work_mode,
        compensation_text=opp.compensation_text,
        required_skills=list(opp.required_skills or []),
        description=opp.description,
        apply_url=opp.apply_url,
        application_deadline=opp.application_deadline,
        is_expired=is_expired,
        days_until_deadline=days_until,
        source_name=opp.source_name,
        source_url=opp.source_url,
        posted_at=opp.posted_at,
        last_synced_at=opp.last_synced_at,
        compatibility_score=score,
        compatibility_breakdown=breakdown,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        is_saved=saved_row is not None,
        tracked_application_id=saved_row.linked_application_id if saved_row else None,
    )
