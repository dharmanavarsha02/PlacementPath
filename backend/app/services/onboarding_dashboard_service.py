from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.data.resource_catalog import (
    LEARNING_TRACKS,
    RESOURCE_CATALOG,
    TRACK_SLUGS,
    ResourceItem,
)
from app.models.activity import Activity
from app.models.coding_profile import CodingProfile
from app.models.daily_task import DailyTask
from app.models.dsa_problem import DSAProblem
from app.models.dsa_target import DSATarget
from app.models.portfolio import Portfolio
from app.models.roadmap_task import RoadmapTask
from app.models.skill import Skill
from app.models.student_profile import (
    DEFAULT_ENABLED_TRACKS,
    DEFAULT_STUDY_DAYS,
    StudentProfile,
)
from app.models.user import User
from app.models.user_settings import UserSettings
from app.schemas.onboarding import (
    ActionableDailyTaskResponse,
    CareerPulseEventItem,
    CurrentFocusResponse,
    DashboardCareerPulseResponse,
    ExternalProfilesStepPayload,
    MentorDailyAdviceResponse,
    OnboardingCompleteResponse,
    OnboardingProfileResponse,
    OnboardingProfileUpdateRequest,
    SkillAssessmentPayload,
    TodayCommandCentreResponse,
    TrackOptionResponse,
    UpcomingRevisionSummary,
    WeeklyPrepSummaryResponse,
)
from app.services.ai_assistant_service import ROLE_SKILL_BENCHMARKS, resolve_role_key
from app.services.ai_provider_service import get_provider_status
from app.services.dsa_analytics_service import build_dsa_analytics


TRACK_LABEL_MAP = {t["slug"]: t["label"] for t in LEARNING_TRACKS}


def get_or_create_student_profile(db: Session, user: User) -> StudentProfile:
    profile = db.scalar(
        select(StudentProfile).where(StudentProfile.user_id == user.id)
    )
    if profile is not None:
        return profile

    stmt = (
        pg_insert(StudentProfile)
        .values(
            user_id=user.id,
            enabled_tracks=list(DEFAULT_ENABLED_TRACKS),
            preferred_study_days=list(DEFAULT_STUDY_DAYS),
            skill_assessment=SkillAssessmentPayload().model_dump(),
        )
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    db.execute(stmt)
    db.commit()

    profile = db.scalar(
        select(StudentProfile).where(StudentProfile.user_id == user.id)
    )
    assert profile is not None
    return profile


def _user_has_existing_data(db: Session, user_id: int) -> bool:
    counts = [
        db.scalar(select(func.count(DSAProblem.id)).where(DSAProblem.user_id == user_id)) or 0,
        db.scalar(select(func.count(Skill.id)).where(Skill.user_id == user_id)) or 0,
        db.scalar(select(func.count(RoadmapTask.id)).where(RoadmapTask.user_id == user_id)) or 0,
        db.scalar(select(func.count(DailyTask.id)).where(DailyTask.user_id == user_id)) or 0,
    ]
    return sum(counts) > 0


def _sanitize_tracks(tracks: list[str] | None) -> list[str]:
    if not tracks:
        return list(DEFAULT_ENABLED_TRACKS)
    valid = [t for t in dict.fromkeys(tracks) if t in TRACK_SLUGS]
    return valid or ["dsa"]


def serialize_onboarding_profile(
    db: Session,
    user: User,
) -> OnboardingProfileResponse:
    profile = get_or_create_student_profile(db, user)
    portfolio = db.scalar(select(Portfolio).where(Portfolio.user_id == user.id))
    coding_profiles = {
        cp.platform: cp.username
        for cp in db.scalars(
            select(CodingProfile).where(CodingProfile.user_id == user.id)
        ).all()
    }

    raw_assess = profile.skill_assessment or {}
    assessment = SkillAssessmentPayload(
        programming_languages=list(raw_assess.get("programming_languages") or []),
        dsa_level=raw_assess.get("dsa_level", "Beginner"),
        development_level=raw_assess.get("development_level", "Beginner"),
        ai_tech_level=raw_assess.get("ai_tech_level", "Beginner"),
        aptitude_level=raw_assess.get("aptitude_level", "Beginner"),
        communication_level=raw_assess.get("communication_level", "Intermediate"),
    )

    return OnboardingProfileResponse(
        name=user.name,
        email=user.email,
        college=user.college,
        degree=profile.degree,
        branch=profile.branch,
        graduation_year=user.graduation_year,
        current_academic_year=profile.current_academic_year,
        cgpa=profile.cgpa,
        target_role=user.target_role,
        target_placement_date=profile.target_placement_date,
        preferred_industries=list(profile.preferred_industries or []),
        expected_salary_range=profile.expected_salary_range,
        opportunity_preference=profile.opportunity_preference,
        skill_assessment=assessment,
        external_profiles=ExternalProfilesStepPayload(
            leetcode_username=coding_profiles.get("leetcode"),
            hackerrank_username=coding_profiles.get("hackerrank"),
            geeksforgeeks_username=coding_profiles.get("geeksforgeeks"),
            github_url=portfolio.github if portfolio else None,
            linkedin_url=portfolio.linkedin if portfolio else None,
        ),
        daily_study_minutes=profile.daily_study_minutes,
        preferred_study_days=list(profile.preferred_study_days or DEFAULT_STUDY_DAYS),
        enabled_tracks=_sanitize_tracks(profile.enabled_tracks),
        priority_subjects=list(profile.priority_subjects or []),
        existing_prep_notes=profile.existing_prep_notes,
        onboarding_completed=profile.onboarding_completed,
        onboarding_step=profile.onboarding_step,
        has_existing_data=_user_has_existing_data(db, user.id),
        available_tracks=[TrackOptionResponse(**t) for t in LEARNING_TRACKS],
        available_roles=list(ROLE_SKILL_BENCHMARKS.keys()),
    )


def _upsert_optional_coding_handle(
    db: Session,
    user_id: int,
    platform: str,
    username: str | None,
) -> None:
    cleaned = (username or "").strip()
    if not cleaned:
        return
    existing = db.scalar(
        select(CodingProfile).where(
            CodingProfile.user_id == user_id,
            CodingProfile.platform == platform,
        )
    )
    if existing is not None:
        existing.username = cleaned
        return
    db.add(
        CodingProfile(
            user_id=user_id,
            platform=platform,
            username=cleaned,
            sync_mode="auto_public" if platform == "leetcode" else "manual",
            is_verified=False,
            last_sync_status="pending" if platform == "leetcode" else "manual",
        )
    )


def update_onboarding_profile(
    db: Session,
    user: User,
    payload: OnboardingProfileUpdateRequest,
) -> OnboardingProfileResponse:
    profile = get_or_create_student_profile(db, user)
    fields = payload.model_fields_set

    if "name" in fields and payload.name:
        user.name = payload.name
    if "college" in fields:
        user.college = payload.college or None
    if "graduation_year" in fields:
        user.graduation_year = payload.graduation_year
    if "target_role" in fields:
        user.target_role = payload.target_role or None

    if "degree" in fields:
        profile.degree = payload.degree or None
    if "branch" in fields:
        profile.branch = payload.branch or None
    if "current_academic_year" in fields:
        profile.current_academic_year = payload.current_academic_year or None
    if "cgpa" in fields:
        profile.cgpa = payload.cgpa
    if "target_placement_date" in fields:
        profile.target_placement_date = payload.target_placement_date
    if "preferred_industries" in fields and payload.preferred_industries is not None:
        profile.preferred_industries = [i.strip() for i in payload.preferred_industries if i.strip()]
    if "expected_salary_range" in fields:
        profile.expected_salary_range = payload.expected_salary_range or None
    if "opportunity_preference" in fields and payload.opportunity_preference:
        profile.opportunity_preference = payload.opportunity_preference
    if "skill_assessment" in fields and payload.skill_assessment is not None:
        profile.skill_assessment = payload.skill_assessment.model_dump()
    if "daily_study_minutes" in fields and payload.daily_study_minutes is not None:
        profile.daily_study_minutes = payload.daily_study_minutes
        # Sync a reasonable daily DSA problem target with settings
        dsa_daily = max(1, min(6, payload.daily_study_minutes // 45))
        settings = db.scalar(select(UserSettings).where(UserSettings.user_id == user.id))
        if settings is not None:
            settings.daily_dsa_goal = dsa_daily
        dsa_target = db.scalar(select(DSATarget).where(DSATarget.user_id == user.id))
        if dsa_target is not None:
            dsa_target.daily_target = dsa_daily
    if "preferred_study_days" in fields and payload.preferred_study_days is not None:
        profile.preferred_study_days = list(dict.fromkeys(payload.preferred_study_days))
    if "enabled_tracks" in fields and payload.enabled_tracks is not None:
        profile.enabled_tracks = _sanitize_tracks(payload.enabled_tracks)
    if "priority_subjects" in fields and payload.priority_subjects is not None:
        profile.priority_subjects = [s.strip() for s in payload.priority_subjects if s.strip()]
    if "existing_prep_notes" in fields:
        profile.existing_prep_notes = payload.existing_prep_notes or None
    if "onboarding_step" in fields and payload.onboarding_step is not None:
        profile.onboarding_step = payload.onboarding_step

    if "external_profiles" in fields and payload.external_profiles is not None:
        ext = payload.external_profiles
        _upsert_optional_coding_handle(db, user.id, "leetcode", ext.leetcode_username)
        _upsert_optional_coding_handle(db, user.id, "hackerrank", ext.hackerrank_username)
        _upsert_optional_coding_handle(db, user.id, "geeksforgeeks", ext.geeksforgeeks_username)

        if ext.github_url or ext.linkedin_url:
            portfolio = db.scalar(select(Portfolio).where(Portfolio.user_id == user.id))
            if portfolio is None:
                portfolio = Portfolio(user_id=user.id)
                db.add(portfolio)
            if ext.github_url:
                portfolio.github = ext.github_url
            if ext.linkedin_url:
                portfolio.linkedin = ext.linkedin_url

    db.commit()
    db.refresh(user)
    db.refresh(profile)
    return serialize_onboarding_profile(db, user)


def _select_catalog_candidates(
    track_slug: str,
    level: str,
    target_role: str,
    weak_topics: set[str],
    solved_titles_lower: set[str],
    completed_catalog_keys: set[str],
    recent_catalog_keys: set[str],
) -> list[ResourceItem]:
    hard_excluded = completed_catalog_keys | recent_catalog_keys
    items = [
        item
        for item in RESOURCE_CATALOG
        if item.track_slug == track_slug
        and item.title.lower() not in solved_titles_lower
        and item.key not in hard_excluded
    ]
    if not items:
        # Fallback: relax 3-day recency window, but still NEVER repeat completed tasks
        items = [
            item
            for item in RESOURCE_CATALOG
            if item.track_slug == track_slug
            and item.title.lower() not in solved_titles_lower
            and item.key not in completed_catalog_keys
        ]

    level_order = {
        "Beginner": {"Beginner": 0, "Intermediate": 1, "Advanced": 2},
        "Intermediate": {"Intermediate": 0, "Beginner": 1, "Advanced": 2},
        "Advanced": {"Advanced": 0, "Intermediate": 1, "Beginner": 2},
    }.get(level, {"Beginner": 0, "Intermediate": 1, "Advanced": 2})

    def rank(item: ResourceItem) -> tuple[int, int, int, str]:
        weak_hit = 0 if item.topic.lower() in weak_topics else 1
        if item.roles:
            role_hit = 0 if target_role in item.roles else 2
        else:
            role_hit = 1
        lvl_hit = level_order.get(item.level_band, 1)
        return (weak_hit, role_hit, lvl_hit, item.key)

    return sorted(items, key=rank)


def generate_today_plan(
    db: Session,
    user: User,
    replace_pending: bool = True,
) -> list[DailyTask]:
    today = date.today()
    profile = get_or_create_student_profile(db, user)
    target_role = resolve_role_key(user.target_role)
    enabled_tracks = _sanitize_tracks(profile.enabled_tracks)
    budget_minutes = max(30, min(480, profile.daily_study_minutes or 90))
    assess = profile.skill_assessment or {}

    existing_today = list(
        db.scalars(
            select(DailyTask)
            .where(DailyTask.user_id == user.id, DailyTask.due_date == today)
            .order_by(DailyTask.id.asc())
        ).all()
    )

    if replace_pending:
        for task in existing_today:
            if task.ai_generated and task.status == "pending":
                db.delete(task)
        db.flush()
        kept_today = [
            t for t in existing_today if not (t.ai_generated and t.status == "pending")
        ]
    else:
        kept_today = existing_today

    used_minutes = sum(
        t.estimated_minutes for t in kept_today if t.status in ("pending", "completed")
    )
    existing_keys = {t.source_catalog_key for t in kept_today if t.source_catalog_key}
    existing_titles = {t.title.strip().lower() for t in kept_today}

    # Never repeat already-completed catalog tasks when fresh items exist;
    # also avoid repeating tasks scheduled in the previous 3 days.
    completed_keys = set(
        db.scalars(
            select(DailyTask.source_catalog_key).where(
                DailyTask.user_id == user.id,
                DailyTask.completed.is_(True),
                DailyTask.source_catalog_key.is_not(None),
            )
        ).all()
    )
    recent_cutoff = today - timedelta(days=3)
    recent_keys = set(
        db.scalars(
            select(DailyTask.source_catalog_key).where(
                DailyTask.user_id == user.id,
                DailyTask.due_date >= recent_cutoff,
                DailyTask.due_date < today,
                DailyTask.source_catalog_key.is_not(None),
            )
        ).all()
    )
    excluded_keys = completed_keys | recent_keys | existing_keys

    dsa_analytics = build_dsa_analytics(db, user.id)
    solved_titles_lower = {
        p.title.strip().lower()
        for p in db.scalars(
            select(DSAProblem).where(
                DSAProblem.user_id == user.id,
                DSAProblem.status == "Solved",
            )
        ).all()
    }
    weak_topics_lower = {w.topic.lower() for w in dsa_analytics.weak_topics}
    focus_dsa_slug = (profile.track_focus_topics or {}).get("dsa")
    if focus_dsa_slug:
        from app.data.preparation_curriculum import TOPICS_BY_SLUG
        focus_topic_obj = TOPICS_BY_SLUG.get(focus_dsa_slug)
        if focus_topic_obj is not None:
            weak_topics_lower.add(focus_topic_obj.title.lower())

    created_tasks: list[DailyTask] = []

    # 1. Prioritize 1 due spaced-repetition revision item if it fits strictly within budget
    due_revs = [
        r for r in dsa_analytics.revision_queue if r.urgency in ("Overdue", "Due today")
    ]
    if due_revs and used_minutes + 20 <= budget_minutes:
        rev = due_revs[0]
        rev_title = f"Revise: {rev.title}"
        if rev_title.lower() not in existing_titles:
            t = DailyTask(
                user_id=user.id,
                title=rev_title,
                due_date=today,
                completed=False,
                category=f"Revision – {rev.topic}",
                track_slug="dsa",
                topic=rev.topic,
                difficulty=rev.difficulty,
                estimated_minutes=20,
                platform="LeetCode" if (rev.problem_link and "leetcode.com" in rev.problem_link) else "DSA Revision",
                resource_url=rev.problem_link,
                status="pending",
                source_problem_id=rev.problem_id,
                ai_generated=True,
            )
            db.add(t)
            created_tasks.append(t)
            existing_titles.add(rev_title.lower())
            used_minutes += 20

    # 2. Pick balanced real-URL tasks across enabled tracks strictly within daily_study_minutes
    level_by_track = {
        "dsa": assess.get("dsa_level", "Beginner"),
        "aptitude": assess.get("aptitude_level", "Beginner"),
        "development": assess.get("development_level", "Beginner"),
        "ai_tech": assess.get("ai_tech_level", "Beginner"),
        "core_cs": assess.get("dsa_level", "Beginner"),
        "communication": assess.get("communication_level", "Intermediate"),
    }

    # Order tracks dynamically based on target role so different career goals produce distinct plans
    role_track_priority = {
        "Frontend Developer": ["ai_tech", "development", "dsa", "core_cs", "aptitude", "communication"],
        "Backend Developer": ["dsa", "ai_tech", "core_cs", "development", "aptitude", "communication"],
        "Full Stack Developer": ["dsa", "development", "ai_tech", "core_cs", "aptitude", "communication"],
        "Data Analyst": ["ai_tech", "aptitude", "dsa", "core_cs", "communication", "development"],
        "Data Engineer": ["ai_tech", "core_cs", "dsa", "development", "aptitude", "communication"],
        "AI Engineer": ["ai_tech", "dsa", "development", "core_cs", "aptitude", "communication"],
    }.get(target_role, ["dsa", "ai_tech", "development", "core_cs", "aptitude", "communication"])

    ordered_tracks = [tr for tr in role_track_priority if tr in enabled_tracks] + [
        tr for tr in enabled_tracks if tr not in role_track_priority
    ]
    track_queues = {
        tr: _select_catalog_candidates(
            track_slug=tr,
            level=level_by_track.get(tr, "Beginner"),
            target_role=target_role,
            weak_topics=weak_topics_lower,
            solved_titles_lower=solved_titles_lower,
            completed_catalog_keys=completed_keys | existing_keys,
            recent_catalog_keys=recent_keys,
        )
        for tr in ordered_tracks
    }

    max_tasks = 6
    rounds = 0
    while (
        len(kept_today) + len(created_tasks) < max_tasks
        and used_minutes < budget_minutes
        and rounds < 3
    ):
        added_in_round = False
        for tr in ordered_tracks:
            if len(kept_today) + len(created_tasks) >= max_tasks:
                break
            queue = track_queues.get(tr, [])
            picked: ResourceItem | None = None
            while queue:
                cand = queue.pop(0)
                if cand.key in existing_keys or cand.title.lower() in existing_titles:
                    continue
                # Strict daily study time budget enforcement: never exceed daily_study_minutes
                if used_minutes + cand.estimated_minutes > budget_minutes:
                    continue
                picked = cand
                break

            if picked is not None:
                t = DailyTask(
                    user_id=user.id,
                    title=picked.title,
                    due_date=today,
                    completed=False,
                    category=picked.category,
                    track_slug=picked.track_slug,
                    topic=picked.topic,
                    difficulty=picked.difficulty,
                    estimated_minutes=picked.estimated_minutes,
                    platform=picked.platform,
                    resource_url=picked.resource_url,
                    status="pending",
                    source_catalog_key=picked.key,
                    ai_generated=True,
                )
                db.add(t)
                created_tasks.append(t)
                existing_keys.add(picked.key)
                existing_titles.add(picked.title.lower())
                used_minutes += picked.estimated_minutes
                added_in_round = True

                if used_minutes >= budget_minutes:
                    break

        if not added_in_round:
            break
        rounds += 1

    db.flush()
    return created_tasks


def complete_onboarding(
    db: Session,
    user: User,
    payload: OnboardingProfileUpdateRequest | None = None,
) -> OnboardingCompleteResponse:
    if payload is not None:
        update_onboarding_profile(db, user, payload)

    profile = get_or_create_student_profile(db, user)
    profile.onboarding_completed = True
    profile.onboarding_step = 5
    profile.onboarding_completed_at = datetime.now(timezone.utc)

    # 1. Seed initial skills from selected programming languages (never overwrite existing)
    assess = profile.skill_assessment or {}
    existing_skills_lower = {
        s.skill_name.strip().lower()
        for s in db.scalars(select(Skill).where(Skill.user_id == user.id)).all()
    }
    prof_by_level = {"Beginner": 30, "Intermediate": 60, "Advanced": 85}
    base_prof = prof_by_level.get(assess.get("development_level", "Beginner"), 35)
    skills_seeded = 0
    for lang in assess.get("programming_languages") or []:
        cleaned = str(lang).strip()
        if cleaned and cleaned.lower() not in existing_skills_lower:
            db.add(
                Skill(
                    user_id=user.id,
                    skill_name=cleaned,
                    proficiency=base_prof,
                    status="Completed" if base_prof >= 80 else "Learning",
                )
            )
            existing_skills_lower.add(cleaned.lower())
            skills_seeded += 1

    # 2. Generate initial realistic personalized roadmap milestones (duplicate-safe)
    target_role = resolve_role_key(user.target_role)
    enabled_tracks = _sanitize_tracks(profile.enabled_tracks)
    existing_roadmap_lower = {
        r.title.strip().lower()
        for r in db.scalars(select(RoadmapTask).where(RoadmapTask.user_id == user.id)).all()
    }

    roadmap_templates: list[tuple[int, str, str, str]] = [
        (1, "dsa", "Master Arrays, Strings & Hashing fundamentals", "Solve curated LeetCode & HackerRank Easy-Medium problems independently."),
        (1, "core_cs", "Revise OOP & DBMS indexing fundamentals", "Cover four pillars of OOP, normalization, ACID, and B-Tree indexes."),
        (2, "dsa", "Build fluency in Two Pointers, Sliding Window & Binary Search", "Practise pattern recognition and Big-O complexity justification."),
        (2, "aptitude", "Complete Quantitative Aptitude & Logical Reasoning foundations", "Practise Percentages, Time & Work, and Number Series on IndiaBix."),
        (3, "development", f"Ship a quantified milestone for your {target_role} portfolio project", "Add automated tests, clean API error handling, and architecture docs."),
        (3, "ai_tech", f"Complete role-focused technical modules for {target_role}", "Follow verified official documentation & Microsoft Learn fundamentals."),
        (4, "dsa", "Tackle Trees, Graphs & Dynamic Programming patterns", "Track attempt quality and schedule spaced-repetition reviews for hard problems."),
        (4, "communication", "Rehearse JAM topics & STAR behavioral interview answers", "Practise concise 60–120s explanations of your engineering decisions."),
    ]

    roadmap_created = 0
    for week, track_slug, title, desc in roadmap_templates:
        if track_slug not in enabled_tracks:
            continue
        if title.lower() in existing_roadmap_lower:
            continue
        db.add(
            RoadmapTask(
                user_id=user.id,
                title=title,
                description=desc,
                week_number=week,
                completed=False,
                due_date=date.today() + timedelta(days=week * 7),
            )
        )
        existing_roadmap_lower.add(title.lower())
        roadmap_created += 1

    # 3. Generate Today's Preparation Plan
    today_tasks = generate_today_plan(db, user, replace_pending=True)

    db.add(
        Activity(
            user_id=user.id,
            activity_type="onboarding-completed",
            label=f"Completed PlacementPath onboarding for {target_role}",
        )
    )
    db.commit()

    return OnboardingCompleteResponse(
        onboarding_completed=True,
        roadmap_tasks_created=roadmap_created,
        today_tasks_created=len(today_tasks),
        skills_seeded=skills_seeded,
        message=(
            f"Personalised plan ready for {target_role}: "
            f"{len(today_tasks)} daily task(s) scheduled within your {profile.daily_study_minutes} min/day budget."
        ),
    )


def _serialize_daily_task(t: DailyTask) -> ActionableDailyTaskResponse:
    return ActionableDailyTaskResponse(
        id=t.id,
        title=t.title,
        due_date=t.due_date,
        completed=t.completed,
        completed_at=t.completed_at,
        category=t.category,
        track_slug=t.track_slug,
        topic=t.topic,
        difficulty=t.difficulty,
        estimated_minutes=t.estimated_minutes,
        platform=t.platform,
        resource_url=t.resource_url,
        status=t.status,
        source_problem_id=t.source_problem_id,
        source_catalog_key=t.source_catalog_key,
        ai_generated=t.ai_generated,
    )


def build_today_command_centre(
    db: Session,
    user: User,
) -> TodayCommandCentreResponse:
    today = date.today()
    profile = get_or_create_student_profile(db, user)
    enabled_tracks = _sanitize_tracks(profile.enabled_tracks)

    today_tasks = list(
        db.scalars(
            select(DailyTask)
            .where(DailyTask.user_id == user.id, DailyTask.due_date == today)
            .order_by(DailyTask.id.asc())
        ).all()
    )

    # Auto-generate today's plan once onboarding is complete and today has zero tasks
    if not today_tasks and profile.onboarding_completed:
        generate_today_plan(db, user, replace_pending=False)
        db.commit()
        today_tasks = list(
            db.scalars(
                select(DailyTask)
                .where(DailyTask.user_id == user.id, DailyTask.due_date == today)
                .order_by(DailyTask.id.asc())
            ).all()
        )

    visible_tasks = [t for t in today_tasks if t.status != "rescheduled"]
    active_tasks = [t for t in visible_tasks if t.status != "skipped"]
    completed_tasks = [t for t in active_tasks if t.status == "completed" or t.completed]
    pending_tasks = [t for t in active_tasks if t.status == "pending" and not t.completed]

    total_active = len(active_tasks)
    completed_count = len(completed_tasks)
    completion_pct = round((completed_count / total_active) * 100) if total_active > 0 else 0
    remaining_mins = sum(t.estimated_minutes for t in pending_tasks)
    planned_mins = sum(t.estimated_minutes for t in active_tasks)

    dsa_analytics = build_dsa_analytics(db, user.id)

    # Weekly tasks completed (real persisted daily_tasks)
    seven_days_ago = today - timedelta(days=6)
    tasks_completed_7d = (
        db.scalar(
            select(func.count(DailyTask.id)).where(
                DailyTask.user_id == user.id,
                DailyTask.due_date >= seven_days_ago,
                DailyTask.completed.is_(True),
            )
        )
        or 0
    )

    # External synced profiles summary — clearly separated from manual tracker
    coding_profiles = list(
        db.scalars(select(CodingProfile).where(CodingProfile.user_id == user.id)).all()
    )
    auto_synced_solved = sum(
        (cp.total_solved or 0)
        for cp in coding_profiles
        if cp.sync_mode == "auto_public" and cp.last_sync_status == "synced"
    )
    if auto_synced_solved > 0:
        sync_note = "Synced from public LeetCode profile (separate from manually tracked DSA)"
    elif coding_profiles:
        sync_note = "Profiles linked — sync LeetCode in My Profile to pull public stats"
    else:
        sync_note = "No external coding profile synced yet"

    # Current focus & Continue Learning CTA
    if pending_tasks:
        first = pending_tasks[0]
        focus = CurrentFocusResponse(
            topic=first.topic or first.category,
            track_label=TRACK_LABEL_MAP.get(first.track_slug or "", first.category),
            next_task_id=first.id,
            next_task_title=first.title,
            next_task_platform=first.platform,
            next_task_url=first.resource_url,
            cta_label=f"Continue: {first.title}" if len(first.title) <= 34 else "Continue Learning",
            target_page="My Preparation",
        )
    else:
        next_rm = db.scalar(
            select(RoadmapTask)
            .where(RoadmapTask.user_id == user.id, RoadmapTask.completed.is_(False))
            .order_by(RoadmapTask.week_number.asc(), RoadmapTask.id.asc())
            .limit(1)
        )
        focus = CurrentFocusResponse(
            topic=next_rm.title if next_rm else "All scheduled tasks complete for today",
            track_label=f"Week {next_rm.week_number} Milestone" if next_rm else "Daily Goal Met",
            next_task_id=None,
            next_task_title=next_rm.title if next_rm else None,
            next_task_platform=None,
            next_task_url=None,
            cta_label="Open My Preparation",
            target_page="My Preparation",
        )

    # Upcoming revisions
    revisions = [
        UpcomingRevisionSummary(
            problem_id=r.problem_id,
            title=r.title,
            topic=r.topic,
            difficulty=r.difficulty,
            problem_link=r.problem_link,
            urgency=r.urgency,
            reason=r.reason,
        )
        for r in dsa_analytics.revision_queue[:4]
    ]

    # Contextual AI Mentor daily advice (honestly reporting active provider mode)
    provider_status = get_provider_status()
    target_role_display = user.target_role or "your target software role"
    weak_alert: str | None = (
        f"Weak topic flagged: {dsa_analytics.weak_topics[0].topic}"
        if dsa_analytics.weak_topics
        else None
    )
    weekly_insight = (
        f"{int(tasks_completed_7d)} task(s) completed · {dsa_analytics.consistency.active_days_last_7}/7 active days"
        f" ({dsa_analytics.consistency.current_streak_days}d streak)"
    )

    if not profile.onboarding_completed:
        headline = "Personalise your preparation roadmap in 2 minutes"
        advice_msg = (
            "Complete your 5-step onboarding (academic profile, target role, skill levels, and daily study time) "
            "so PlacementPath can tailor your daily tasks, resource links, and revision schedule."
        )
        reason_rec = "No onboarding preferences saved yet."
        next_action = "Complete 5-step setup"
        target_page = "Dashboard"
        suggested_q = "What should I study today?"
    elif dsa_analytics.due_revisions_count > 0:
        headline = f"Clear {dsa_analytics.due_revisions_count} due DSA revision(s) first"
        advice_msg = (
            f"Spaced repetition strengthens recall fastest. Start with your due revision item before "
            f"moving into new {target_role_display} tasks ({remaining_mins} min left today)."
        )
        reason_rec = f"Rule: {dsa_analytics.due_revisions_count} spaced-repetition revision(s) are overdue or due today."
        next_action = "Review due problems in My Preparation"
        target_page = "My Preparation"
        suggested_q = "What should I revise this week?"
    elif dsa_analytics.weak_topics:
        weak_name = dsa_analytics.weak_topics[0].topic
        headline = f"Prioritise {weak_name} to lift interview readiness"
        advice_msg = (
            f"Your recent attempt data shows {weak_name} as a weak topic. Focus on solving today's "
            f"scheduled problem independently before checking hints ({remaining_mins} min remaining)."
        )
        reason_rec = f"Rule: {weak_name} currently has the lowest mastery in your recorded DSA attempts."
        next_action = f"Practise {weak_name} in My Preparation"
        target_page = "My Preparation"
        suggested_q = f"Why am I struggling with {weak_name.lower()}?"
    elif pending_tasks:
        headline = f"{len(pending_tasks)} focused task(s) queued ({remaining_mins} min left)"
        advice_msg = (
            f"Work through today's plan for {target_role_display} one block at a time. "
            f"Click Start to open the official platform directly, then mark Done to update My Progress."
        )
        reason_rec = f"Matched to your {profile.study_mode.replace('_', ' ')} mode ({profile.daily_study_minutes} min/day budget)."
        next_action = "Review full plan & weekly review in AI Mentor"
        target_page = "AI Mentor"
        suggested_q = "What should I study today?"
    else:
        headline = "Today's plan complete — great consistency"
        advice_msg = (
            f"You completed {completed_count} task(s) today. Consider a 10-minute mock interview round "
            f"or inspecting your Weekly Review before wrapping up."
        )
        reason_rec = "All active tasks scheduled for today are completed."
        next_action = "View Weekly Review in AI Mentor"
        target_page = "AI Mentor"
        suggested_q = "Analyse my preparation progress."

    days_left = (
        (profile.target_placement_date - today).days
        if profile.target_placement_date is not None
        else None
    )

    # Compact Phase 6 Career Pulse for Dashboard
    from app.models.application import Application
    from app.models.career import CompanyPrepPlan, ResumeBuilderVersion
    from app.models.job_opportunity import SavedOpportunity
    from app.models.resume_analysis import ResumeAnalysis
    from app.services.readiness_service import compute_placement_readiness

    horizon = today + timedelta(days=30)
    user_apps = list(
        db.scalars(select(Application).where(Application.user_id == user.id)).all()
    )
    upcoming_deadlines: list[CareerPulseEventItem] = []
    scheduled_interviews: list[CareerPulseEventItem] = []
    for a in user_apps:
        if a.status in ("Rejected", "Withdrawn"):
            continue
        if a.interview_date is not None and today <= a.interview_date.date() <= horizon:
            scheduled_interviews.append(
                CareerPulseEventItem(
                    application_id=a.id,
                    company_name=a.company_name,
                    job_role=a.job_role,
                    event_type="interview",
                    event_date=a.interview_date.date().isoformat(),
                    status=a.status,
                )
            )
        elif a.status in ("Interview", "Interview scheduled", "Assessment scheduled"):
            scheduled_interviews.append(
                CareerPulseEventItem(
                    application_id=a.id,
                    company_name=a.company_name,
                    job_role=a.job_role,
                    event_type="interview",
                    event_date=(a.deadline or a.application_date).isoformat(),
                    status=a.status,
                )
            )
        if a.deadline is not None and today <= a.deadline <= horizon:
            upcoming_deadlines.append(
                CareerPulseEventItem(
                    application_id=a.id,
                    company_name=a.company_name,
                    job_role=a.job_role,
                    event_type="deadline",
                    event_date=a.deadline.isoformat(),
                    status=a.status,
                )
            )
    upcoming_deadlines.sort(key=lambda item: item.event_date)
    scheduled_interviews.sort(key=lambda item: item.event_date)

    portfolio_row = db.scalar(select(Portfolio).where(Portfolio.user_id == user.id))
    builder_count = (
        db.scalar(
            select(func.count(ResumeBuilderVersion.id)).where(
                ResumeBuilderVersion.user_id == user.id
            )
        )
        or 0
    )
    latest_ra = db.scalar(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.user_id == user.id)
        .order_by(ResumeAnalysis.version_number.desc(), ResumeAnalysis.id.desc())
        .limit(1)
    )
    if builder_count == 0 and not (portfolio_row and portfolio_row.resume_name):
        resume_priority = "Build your first ATS-friendly resume or upload a PDF in My Profile."
    elif latest_ra and latest_ra.missing_skills:
        resume_priority = (
            f"Resume v{latest_ra.version_number} ({latest_ra.overall_score}/100) — "
            f"build missing skill(s): {', '.join(latest_ra.missing_skills[:3])}."
        )
    else:
        resume_priority = "Run Resume Analysis -> JD Match before your next application."

    saved_opps_count = (
        db.scalar(
            select(func.count(SavedOpportunity.id)).where(
                SavedOpportunity.user_id == user.id
            )
        )
        or 0
    )
    company_plans = list(
        db.scalars(
            select(CompanyPrepPlan)
            .where(CompanyPrepPlan.user_id == user.id)
            .order_by(CompanyPrepPlan.updated_at.desc())
            .limit(2)
        ).all()
    )
    readiness_snap = compute_placement_readiness(db, user, persist_snapshot=False)

    career_pulse = DashboardCareerPulseResponse(
        upcoming_deadlines=upcoming_deadlines[:3],
        scheduled_interviews=scheduled_interviews[:3],
        resume_priority=resume_priority,
        saved_opportunities_count=int(saved_opps_count),
        active_company_plans=[
            {
                "id": p.id,
                "company_name": p.company_name,
                "role_title": p.role_title,
                "target_date": p.target_date.isoformat() if p.target_date else None,
            }
            for p in company_plans
        ],
        readiness_score=readiness_snap.overall_score,
        readiness_band=readiness_snap.readiness_band,
    )

    return TodayCommandCentreResponse(
        today_date=today,
        student_name=user.name,
        target_role=user.target_role,
        target_placement_date=profile.target_placement_date,
        days_until_placement=days_left,
        onboarding_completed=profile.onboarding_completed,
        has_existing_data=_user_has_existing_data(db, user.id),
        daily_study_minutes=profile.daily_study_minutes,
        enabled_tracks=enabled_tracks,
        available_tracks=[TrackOptionResponse(**t) for t in LEARNING_TRACKS],
        tasks=[_serialize_daily_task(t) for t in visible_tasks],
        completed_count=completed_count,
        active_count=total_active,
        completion_percent=completion_pct,
        estimated_remaining_minutes=remaining_mins,
        total_planned_minutes=planned_mins,
        current_focus=focus,
        upcoming_revisions=revisions,
        weekly_summary=WeeklyPrepSummaryResponse(
            tasks_completed_7d=int(tasks_completed_7d),
            manually_logged_dsa_solved=dsa_analytics.solved_count,
            external_synced_dsa_solved=auto_synced_solved,
            external_sync_note=sync_note,
            active_days_last_7=dsa_analytics.consistency.active_days_last_7,
            current_streak_days=dsa_analytics.consistency.current_streak_days,
        ),
        mentor_advice=MentorDailyAdviceResponse(
            headline=headline,
            message=advice_msg,
            provider_mode=provider_status.active_provider,
            provider_label=(
                "Deterministic Mentor (Fallback Mode — No AI Key Configured)"
                if provider_status.active_provider == "deterministic_fallback"
                else f"AI Mentor ({provider_status.active_provider})"
            ),
            suggested_question=suggested_q,
            reason_for_recommendation=reason_rec,
            weak_topic_alert=weak_alert,
            weekly_insight=weekly_insight,
            suggested_next_action=next_action,
            target_page=target_page,
        ),
        career_pulse=career_pulse,
    )
