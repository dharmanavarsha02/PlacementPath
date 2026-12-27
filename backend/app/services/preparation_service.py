"""Unified Preparation, Granular Coding Attempt, Revision & Progress Engine (PlacementPath 2.0 Phase 4)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.preparation_curriculum import (
    ALL_TRACKS,
    DSA_TOPICS,
    PROBLEMS_BY_KEY,
    PROBLEMS_BY_TITLE_LOWER,
    RESOURCES_BY_KEY,
    TOPICS_BY_SLUG,
    TRACKS_BY_SLUG,
    CodingProblemSpec,
    CurriculumTopic,
    TrackSpec,
)
from app.models.activity import Activity
from app.models.coding_profile import CodingProfile
from app.models.daily_task import DailyTask
from app.models.dsa_completion import DSACompletion
from app.models.dsa_problem import DSAProblem
from app.models.preparation import (
    CodingProblemAttempt,
    CommunicationSession,
    DevelopmentMilestone,
    TopicResourceProgress,
)
from app.models.student_profile import DEFAULT_ENABLED_TRACKS, StudentProfile
from app.models.user import User
from app.schemas.preparation import (
    CodingAttemptRecordResponse,
    CommunicationSessionCreateRequest,
    CommunicationSessionResponse,
    DevelopmentMilestoneCreateRequest,
    DevelopmentMilestoneResponse,
    DevelopmentMilestoneUpdateRequest,
    EasierProblemRecommendation,
    ExternalProfileComparisonItem,
    MentorPreparationContextResponse,
    PendingRevisionEntry,
    PreparationOverviewResponse,
    RecordCodingAttemptRequest,
    RecordCodingAttemptResponse,
    ToggleResourceRequest,
    ToggleResourceResponse,
    TopicDetailResponse,
    TopicMasteryBreakdown,
    TopicProblemItemResponse,
    TopicResourceItemResponse,
    TrackDetailResponse,
    TrackFocusUpdateRequest,
    TrackSummaryResponse,
    UnifiedProgressResponse,
)
from app.services.ai_provider_service import get_provider_status
from app.services.onboarding_dashboard_service import (
    _sanitize_tracks,
    get_or_create_student_profile,
)

SOLVED_ATTEMPT_STATUSES = {
    "solved_independently",
    "solved_with_hints",
    "solved_after_solution",
}
ASSISTED_ATTEMPT_STATUSES = {
    "solved_with_hints",
    "solved_after_solution",
}
INDEPENDENT_REVISION_LADDER_DAYS = (7, 14, 30, 60)

MASTERY_METHODOLOGY_TEXT = (
    "Topic mastery combines concept completion (25%), independent problem solving (40% — "
    "assisted solves earn partial credit until solved independently), difficulty coverage (20%), "
    "and revision health (15%). For non-DSA tracks, mastery reflects completed resources, "
    "logged project milestones or practice sessions, and timely revisions. Classifications are "
    "study indicators only and never guarantee placement outcomes."
)

COMMUNICATION_DISCLAIMER = (
    "Self-guided speaking & HR practice log. PlacementPath records your manual practice sessions "
    "and reflection notes — it does not claim automated speech or audio evaluation."
)


def _normalize_title(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _compute_revision_schedule(
    attempt_status: str,
    prior_independent_count: int,
    now: datetime,
) -> tuple[datetime | None, str]:
    """Configurable spaced repetition scheduling following exact Phase 4 rules."""
    if attempt_status == "solved_independently":
        idx = min(prior_independent_count, len(INDEPENDENT_REVISION_LADDER_DAYS) - 1)
        days = INDEPENDENT_REVISION_LADDER_DAYS[idx]
        return (
            now + timedelta(days=days),
            f"Solved independently (#{prior_independent_count + 1}): scheduled for revision in {days} days.",
        )
    if attempt_status == "solved_with_hints":
        return (
            now + timedelta(days=3),
            "Solved with hints: scheduled for independent reattempt in 3 days.",
        )
    if attempt_status == "solved_after_solution":
        return (
            now + timedelta(days=1),
            "Solved after viewing solution: scheduled for fresh reattempt in 1 day.",
        )
    if attempt_status == "needs_revision":
        return (
            now + timedelta(days=2),
            "Marked for revision: scheduled in 2 days.",
        )
    if attempt_status == "attempted_unable":
        return (
            now + timedelta(days=1),
            "Unable to solve yet: review prerequisites & try an easier related problem before reattempting tomorrow.",
        )
    return None, "Recorded without scheduling a revision."


def _find_easier_recommendation(
    problem: CodingProblemSpec,
    solved_keys: set[str],
) -> tuple[str | None, EasierProblemRecommendation | None]:
    topic = TOPICS_BY_SLUG.get(problem.topic_slug)
    prereq_note: str | None = None
    if topic and topic.prerequisites:
        prereq_titles = [
            TOPICS_BY_SLUG[p].title for p in topic.prerequisites if p in TOPICS_BY_SLUG
        ]
        if prereq_titles:
            prereq_note = (
                f"Review prerequisite topic(s): {', '.join(prereq_titles)} "
                f"and key concept(s): {', '.join(problem.prerequisites) or topic.title}."
            )
    elif problem.prerequisites:
        prereq_note = f"Review prerequisite concept(s): {', '.join(problem.prerequisites)}."

    diff_rank = {"Easy": 0, "Medium": 1, "Hard": 2}
    current_rank = diff_rank.get(problem.difficulty, 1)

    candidate_pool: list[CodingProblemSpec] = []
    if topic:
        candidate_pool.extend(
            p for p in topic.problems if p.problem_key != problem.problem_key
        )
        for prereq_slug in topic.prerequisites:
            prereq_topic = TOPICS_BY_SLUG.get(prereq_slug)
            if prereq_topic:
                candidate_pool.extend(prereq_topic.problems)

    # Prefer strictly easier unsolved problem, then any Easy problem in same/prerequisite topic
    candidate_pool.sort(
        key=lambda p: (
            0 if diff_rank.get(p.difficulty, 1) < current_rank else 1,
            0 if p.problem_key not in solved_keys else 1,
            diff_rank.get(p.difficulty, 1),
            p.estimated_minutes,
        )
    )

    easier = candidate_pool[0] if candidate_pool else None
    easier_rec = (
        EasierProblemRecommendation(
            problem_key=easier.problem_key,
            title=easier.title,
            topic_slug=easier.topic_slug,
            difficulty=easier.difficulty,
            platform=easier.platform,
            url=easier.url,
            reason=(
                f"Builds confidence in {easier.topic_name} ({easier.difficulty}) "
                f"before retrying {problem.title}."
            ),
        )
        if easier
        else None
    )
    return prereq_note, easier_rec


def _load_user_preparation_state(db: Session, user_id: int) -> dict:
    attempts = list(
        db.scalars(
            select(CodingProblemAttempt)
            .where(CodingProblemAttempt.user_id == user_id)
            .order_by(CodingProblemAttempt.attempted_at.asc(), CodingProblemAttempt.id.asc())
        ).all()
    )
    resources = list(
        db.scalars(
            select(TopicResourceProgress).where(TopicResourceProgress.user_id == user_id)
        ).all()
    )
    dsa_problems = list(
        db.scalars(select(DSAProblem).where(DSAProblem.user_id == user_id)).all()
    )
    milestones = list(
        db.scalars(
            select(DevelopmentMilestone)
            .where(DevelopmentMilestone.user_id == user_id)
            .order_by(DevelopmentMilestone.created_at.desc())
        ).all()
    )
    comm_sessions = list(
        db.scalars(
            select(CommunicationSession)
            .where(CommunicationSession.user_id == user_id)
            .order_by(CommunicationSession.practiced_at.desc())
        ).all()
    )

    attempts_by_key: dict[str, list[CodingProblemAttempt]] = defaultdict(list)
    for att in attempts:
        attempts_by_key[att.problem_key].append(att)

    resource_by_key: dict[str, TopicResourceProgress] = {
        r.resource_key: r for r in resources
    }
    dsa_by_title: dict[str, DSAProblem] = {
        _normalize_title(p.title): p for p in dsa_problems
    }
    milestones_by_topic: dict[str, list[DevelopmentMilestone]] = defaultdict(list)
    for m in milestones:
        milestones_by_topic[m.topic_slug].append(m)

    comm_by_topic: dict[str, list[CommunicationSession]] = defaultdict(list)
    for s in comm_sessions:
        comm_by_topic[s.topic_slug].append(s)

    return {
        "attempts": attempts,
        "attempts_by_key": attempts_by_key,
        "resources": resources,
        "resource_by_key": resource_by_key,
        "dsa_problems": dsa_problems,
        "dsa_by_title": dsa_by_title,
        "milestones": milestones,
        "milestones_by_topic": milestones_by_topic,
        "comm_sessions": comm_sessions,
        "comm_by_topic": comm_by_topic,
    }


def _evaluate_topic_mastery(
    topic: CurriculumTopic,
    state: dict,
    now: datetime,
) -> tuple[TopicMasteryBreakdown, list[TopicResourceItemResponse], list[TopicProblemItemResponse], int]:
    resource_by_key: dict[str, TopicResourceProgress] = state["resource_by_key"]
    attempts_by_key: dict[str, list[CodingProblemAttempt]] = state["attempts_by_key"]
    dsa_by_title: dict[str, DSAProblem] = state["dsa_by_title"]
    milestones_by_topic: dict[str, list[DevelopmentMilestone]] = state["milestones_by_topic"]
    comm_by_topic: dict[str, list[CommunicationSession]] = state["comm_by_topic"]

    res_items: list[TopicResourceItemResponse] = []
    completed_resources = 0
    overdue_revisions = 0

    for res in topic.resources:
        prog = resource_by_key.get(res.key)
        is_done = bool(prog and prog.completed)
        if is_done:
            completed_resources += 1
        if prog and prog.next_revision_at and prog.next_revision_at <= now:
            overdue_revisions += 1
        res_items.append(
            TopicResourceItemResponse(
                key=res.key,
                title=res.title,
                platform=res.platform,
                url=res.url,
                resource_type=res.resource_type,
                estimated_minutes=res.estimated_minutes,
                is_premium=res.is_premium,
                description=res.description,
                completed=is_done,
                completed_at=prog.completed_at if prog else None,
                notes=prog.notes if prog else None,
                next_revision_at=prog.next_revision_at if prog else None,
            )
        )

    concept_score = (
        round((completed_resources / len(topic.resources)) * 100)
        if topic.resources
        else 100
    )

    prob_items: list[TopicProblemItemResponse] = []
    if topic.problems:
        total_probs = len(topic.problems)
        weighted_solve_credit = 0.0
        independent_count = 0
        unique_solved = 0
        total_attempts_in_topic = 0
        needs_revision_flags = 0

        available_diffs = {p.difficulty for p in topic.problems}
        covered_diffs: set[str] = set()

        for spec in topic.problems:
            prob_attempts = attempts_by_key.get(spec.problem_key, [])
            legacy_dsa = dsa_by_title.get(_normalize_title(spec.title))
            attempt_count = len(prob_attempts)
            total_attempts_in_topic += attempt_count

            if prob_attempts:
                latest = prob_attempts[-1]
                latest_status = latest.attempt_status
                last_attempted_at = latest.attempted_at
                next_rev = latest.next_revision_at
                solved_uniquely = any(
                    a.attempt_status in SOLVED_ATTEMPT_STATUSES for a in prob_attempts
                )
                solved_independently = latest_status == "solved_independently"
            elif legacy_dsa is not None:
                # Preserve existing pre-Phase 4 DSAProblem records cleanly
                if legacy_dsa.status == "Solved":
                    latest_status = "solved_independently"
                    solved_uniquely = True
                    solved_independently = True
                elif legacy_dsa.status == "Revision":
                    latest_status = "needs_revision"
                    solved_uniquely = False
                    solved_independently = False
                else:
                    latest_status = "attempted_unable"
                    solved_uniquely = False
                    solved_independently = False
                attempt_count = max(1, (legacy_dsa.revision_count or 0) + 1)
                total_attempts_in_topic += 1
                last_attempted_at = legacy_dsa.last_revised_at or legacy_dsa.created_at
                next_rev = legacy_dsa.next_revision_at
            else:
                latest_status = "not_started"
                solved_uniquely = False
                solved_independently = False
                last_attempted_at = None
                next_rev = None

            revision_due = bool(
                (next_rev is not None and next_rev <= now)
                or latest_status in ("needs_revision", "attempted_unable", "solved_after_solution")
            )
            if revision_due:
                overdue_revisions += 1
            if latest_status in ("needs_revision", "attempted_unable", "solved_after_solution"):
                needs_revision_flags += 1

            if solved_uniquely:
                unique_solved += 1
                covered_diffs.add(spec.difficulty)
                if solved_independently:
                    independent_count += 1
                    weighted_solve_credit += 1.0
                else:
                    weighted_solve_credit += 0.55

            prob_items.append(
                TopicProblemItemResponse(
                    problem_key=spec.problem_key,
                    title=spec.title,
                    platform=spec.platform,
                    platform_problem_id=spec.platform_problem_id,
                    topic_slug=spec.topic_slug,
                    topic_name=spec.topic_name,
                    subtopic=spec.subtopic,
                    difficulty=spec.difficulty,
                    url=spec.url,
                    estimated_minutes=spec.estimated_minutes,
                    prerequisites=list(spec.prerequisites),
                    is_premium=spec.is_premium,
                    latest_status=latest_status,
                    attempt_count=attempt_count,
                    solved_uniquely=solved_uniquely,
                    solved_independently=solved_independently,
                    last_attempted_at=last_attempted_at,
                    next_revision_at=next_rev,
                    revision_due=revision_due,
                )
            )

        independent_solving_score = round((weighted_solve_credit / total_probs) * 100)
        difficulty_coverage_score = (
            round((len(covered_diffs) / len(available_diffs)) * 100)
            if available_diffs
            else 0
        )
        if unique_solved == 0 and total_attempts_in_topic == 0:
            revision_score = 0
        else:
            revision_score = max(0, 100 - (overdue_revisions * 35))

        overall_score = round(
            0.25 * concept_score
            + 0.40 * independent_solving_score
            + 0.20 * difficulty_coverage_score
            + 0.15 * revision_score
        )

        if completed_resources == 0 and total_attempts_in_topic == 0:
            classification = "Not started"
        elif needs_revision_flags > 0 or overdue_revisions > 0:
            classification = "Needs revision"
        elif overall_score >= 75 and independent_count >= 1:
            classification = "Demonstrated proficiency"
        elif total_attempts_in_topic > 0 or overall_score >= 40:
            classification = "Practising"
        else:
            classification = "Learning"

        explanation = (
            f"Concepts {concept_score}% (25%) + Independent Solving {independent_solving_score}% (40%) "
            f"+ Difficulty Coverage {difficulty_coverage_score}% (20%) + Revision Health {revision_score}% (15%). "
            f"{independent_count}/{total_probs} solved independently, {unique_solved}/{total_probs} unique solved."
        )
        return (
            TopicMasteryBreakdown(
                classification=classification,
                score=overall_score,
                concept_score=concept_score,
                independent_solving_score=independent_solving_score,
                difficulty_coverage_score=difficulty_coverage_score,
                revision_score=revision_score,
                explanation=explanation,
            ),
            res_items,
            prob_items,
            overdue_revisions,
        )

    # Non-DSA tracks: evaluate resources + milestones/communication sessions + revisions
    extra_score = 0
    has_extra_activity = False
    if topic.track_slug == "development":
        topic_ms = milestones_by_topic.get(topic.slug, [])
        done_ms = sum(1 for m in topic_ms if m.status == "completed")
        has_extra_activity = len(topic_ms) > 0
        extra_score = 100 if done_ms >= 1 else (40 if topic_ms else 0)
        overall_score = round(0.70 * concept_score + 0.30 * extra_score)
    elif topic.track_slug == "communication":
        topic_sess = comm_by_topic.get(topic.slug, [])
        has_extra_activity = len(topic_sess) > 0
        extra_score = min(100, len(topic_sess) * 50)
        overall_score = round(0.50 * concept_score + 0.50 * extra_score)
    else:
        overall_score = concept_score

    revision_score = 100 if (completed_resources > 0 and overdue_revisions == 0) else (0 if completed_resources == 0 else 40)

    if completed_resources == 0 and not has_extra_activity:
        classification = "Not started"
    elif overdue_revisions > 0:
        classification = "Needs revision"
    elif overall_score >= 80:
        classification = "Demonstrated proficiency"
    elif overall_score >= 45 or has_extra_activity:
        classification = "Practising"
    else:
        classification = "Learning"

    explanation = (
        f"Resources completed: {completed_resources}/{len(topic.resources)} ({concept_score}%)."
        + (
            f" Practice/milestones credit: {extra_score}%."
            if topic.track_slug in ("development", "communication")
            else ""
        )
    )
    return (
        TopicMasteryBreakdown(
            classification=classification,
            score=overall_score,
            concept_score=concept_score,
            independent_solving_score=extra_score,
            difficulty_coverage_score=concept_score,
            revision_score=revision_score,
            explanation=explanation,
        ),
        res_items,
        prob_items,
        overdue_revisions,
    )


def _resolve_current_topic_slug(
    track: TrackSpec,
    profile: StudentProfile,
    topic_masteries: dict[str, TopicMasteryBreakdown],
) -> str:
    # 1. Explicit student-selected topic takes highest priority
    focus_map = profile.track_focus_topics or {}
    saved_slug = focus_map.get(track.slug)
    if saved_slug and any(t.slug == saved_slug for t in track.topics):
        return saved_slug

    # 2. Respect skill level so Intermediate/Advanced students don't start at topic #1 blindly
    assess = profile.skill_assessment or {}
    level_key = {
        "dsa": "dsa_level",
        "aptitude": "aptitude_level",
        "development": "development_level",
        "ai_tech": "ai_tech_level",
        "core_cs": "dsa_level",
        "communication": "communication_level",
    }.get(track.slug, "dsa_level")
    level = assess.get(level_key, "Beginner")

    # Find first topic needing revision or in progress
    for topic in track.topics:
        band = topic_masteries[topic.slug].classification
        if band in ("Needs revision", "Practising", "Learning"):
            return topic.slug

    # Otherwise start at the first non-proficient topic matching student's level band
    if level in ("Intermediate", "Advanced"):
        for topic in track.topics:
            if topic.level_band == level and topic_masteries[topic.slug].classification != "Demonstrated proficiency":
                return topic.slug

    for topic in track.topics:
        if topic_masteries[topic.slug].classification != "Demonstrated proficiency":
            return topic.slug

    return track.topics[-1].slug


def _recommended_next_action_for_topic(
    topic: CurriculumTopic,
    res_items: list[TopicResourceItemResponse],
    prob_items: list[TopicProblemItemResponse],
    mastery: TopicMasteryBreakdown,
) -> str:
    due_prob = next((p for p in prob_items if p.revision_due), None)
    if due_prob:
        return f"Revise {due_prob.title} ({due_prob.platform}) independently"

    next_res = next((r for r in res_items if not r.completed), None)
    if next_res:
        return f"Study: {next_res.title}"

    next_prob = next((p for p in prob_items if not p.solved_uniquely), None)
    if next_prob:
        return f"Solve {next_prob.title} ({next_prob.difficulty} · {next_prob.platform})"

    assisted_prob = next((p for p in prob_items if p.solved_uniquely and not p.solved_independently), None)
    if assisted_prob:
        return f"Reattempt {assisted_prob.title} independently"

    if mastery.classification == "Demonstrated proficiency" and topic.next_topic_slug:
        nxt = TOPICS_BY_SLUG.get(topic.next_topic_slug)
        if nxt:
            return f"Advance to {nxt.title}"

    return f"Review {topic.title} notes or log practice"


def _build_track_summary(
    track: TrackSpec,
    profile: StudentProfile,
    state: dict,
    now: datetime,
) -> tuple[TrackSummaryResponse, dict[str, TopicMasteryBreakdown], str]:
    enabled_tracks = set(_sanitize_tracks(profile.enabled_tracks))
    masteries: dict[str, TopicMasteryBreakdown] = {}
    res_map: dict[str, list[TopicResourceItemResponse]] = {}
    prob_map: dict[str, list[TopicProblemItemResponse]] = {}
    due_total = 0
    completed_topics = 0
    score_sum = 0

    for topic in track.topics:
        m, res_items, prob_items, due_cnt = _evaluate_topic_mastery(topic, state, now)
        masteries[topic.slug] = m
        res_map[topic.slug] = res_items
        prob_map[topic.slug] = prob_items
        due_total += due_cnt
        score_sum += m.score
        if m.classification == "Demonstrated proficiency":
            completed_topics += 1

    current_slug = _resolve_current_topic_slug(track, profile, masteries)
    current_topic = TOPICS_BY_SLUG[current_slug]
    completion_pct = round(score_sum / len(track.topics)) if track.topics else 0
    next_action = _recommended_next_action_for_topic(
        current_topic,
        res_map[current_slug],
        prob_map[current_slug],
        masteries[current_slug],
    )

    summary = TrackSummaryResponse(
        slug=track.slug,
        label=track.label,
        short_label=track.short_label,
        tagline=track.tagline,
        description=track.description,
        enabled=track.slug in enabled_tracks,
        total_topics=len(track.topics),
        completed_topics=completed_topics,
        completion_percent=completion_pct,
        current_topic_slug=current_slug,
        current_topic_title=current_topic.title,
        due_revisions_count=due_total,
        recommended_next_action=next_action,
    )
    return summary, masteries, current_slug


def get_preparation_overview(db: Session, user: User) -> PreparationOverviewResponse:
    now = datetime.now(timezone.utc)
    profile = get_or_create_student_profile(db, user)
    state = _load_user_preparation_state(db, user.id)

    track_summaries: list[TrackSummaryResponse] = []
    total_due = 0
    for track in ALL_TRACKS:
        summary, _, _ = _build_track_summary(track, profile, state, now)
        track_summaries.append(summary)
        total_due += summary.due_revisions_count

    return PreparationOverviewResponse(
        target_role=user.target_role,
        daily_study_minutes=profile.daily_study_minutes,
        enabled_tracks=_sanitize_tracks(profile.enabled_tracks),
        tracks=track_summaries,
        total_due_revisions=total_due,
        mastery_methodology=MASTERY_METHODOLOGY_TEXT,
    )


def get_track_detail(db: Session, user: User, track_slug: str) -> TrackDetailResponse:
    track = TRACKS_BY_SLUG.get(track_slug)
    if track is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Learning track '{track_slug}' not found.",
        )

    now = datetime.now(timezone.utc)
    profile = get_or_create_student_profile(db, user)
    state = _load_user_preparation_state(db, user.id)

    summary, masteries, current_slug = _build_track_summary(track, profile, state, now)

    assess = profile.skill_assessment or {}
    level_key = {
        "dsa": "dsa_level",
        "aptitude": "aptitude_level",
        "development": "development_level",
        "ai_tech": "ai_tech_level",
        "core_cs": "dsa_level",
        "communication": "communication_level",
    }.get(track.slug, "dsa_level")
    current_level = assess.get(level_key, "Beginner")

    topic_details: list[TopicDetailResponse] = []
    for topic in track.topics:
        mastery, res_items, prob_items, due_cnt = _evaluate_topic_mastery(topic, state, now)
        prereq_objs = [
            {
                "slug": p_slug,
                "title": TOPICS_BY_SLUG[p_slug].title,
                "status": masteries[p_slug].classification if p_slug in masteries else "Not started",
            }
            for p_slug in topic.prerequisites
            if p_slug in TOPICS_BY_SLUG
        ]
        prereqs_met = all(
            p["status"] in ("Practising", "Demonstrated proficiency")
            for p in prereq_objs
        ) if prereq_objs else True

        next_topic = TOPICS_BY_SLUG.get(topic.next_topic_slug) if topic.next_topic_slug else None
        topic_details.append(
            TopicDetailResponse(
                slug=topic.slug,
                order=topic.order,
                track_slug=topic.track_slug,
                title=topic.title,
                level_band=topic.level_band,
                concept_overview=topic.concept_overview,
                subtopics=list(topic.subtopics),
                prerequisites=prereq_objs,
                prerequisites_met=prereqs_met,
                completion_criteria=topic.completion_criteria,
                next_topic_slug=topic.next_topic_slug,
                next_topic_title=next_topic.title if next_topic else None,
                is_current_focus=(topic.slug == current_slug),
                mastery=mastery,
                resources=res_items,
                problems=prob_items,
                revision_items_count=due_cnt,
                recommended_next_action=_recommended_next_action_for_topic(
                    topic, res_items, prob_items, mastery
                ),
            )
        )

    dev_milestones = (
        [
            DevelopmentMilestoneResponse(
                id=m.id,
                topic_slug=m.topic_slug,
                project_name=m.project_name,
                milestone_title=m.milestone_title,
                repository_url=m.repository_url,
                status=m.status,
                notes=m.notes,
                completed_at=m.completed_at,
                created_at=m.created_at,
            )
            for m in state["milestones"]
        ]
        if track.slug == "development"
        else []
    )

    comm_sessions = (
        [
            CommunicationSessionResponse(
                id=s.id,
                topic_slug=s.topic_slug,
                prompt_title=s.prompt_title,
                duration_minutes=s.duration_minutes,
                confidence_rating=s.confidence_rating,
                improvement_notes=s.improvement_notes,
                practiced_at=s.practiced_at,
            )
            for s in state["comm_sessions"]
        ]
        if track.slug == "communication"
        else []
    )

    return TrackDetailResponse(
        slug=track.slug,
        label=track.label,
        short_label=track.short_label,
        tagline=track.tagline,
        description=track.description,
        enabled=summary.enabled,
        current_level=current_level,
        current_topic_slug=current_slug,
        completion_percent=summary.completion_percent,
        topics=topic_details,
        development_milestones=dev_milestones,
        communication_sessions=comm_sessions,
        communication_disclaimer=(
            COMMUNICATION_DISCLAIMER if track.slug == "communication" else None
        ),
    )


def update_track_focus(
    db: Session,
    user: User,
    track_slug: str,
    payload: TrackFocusUpdateRequest,
) -> TrackDetailResponse:
    track = TRACKS_BY_SLUG.get(track_slug)
    if track is None:
        raise HTTPException(status_code=404, detail="Learning track not found.")
    if not any(t.slug == payload.topic_slug for t in track.topics):
        raise HTTPException(
            status_code=400,
            detail=f"Topic '{payload.topic_slug}' does not belong to track '{track_slug}'.",
        )

    profile = get_or_create_student_profile(db, user)
    focus_map = dict(profile.track_focus_topics or {})
    focus_map[track_slug] = payload.topic_slug
    profile.track_focus_topics = focus_map

    if payload.level is not None:
        level_key = {
            "dsa": "dsa_level",
            "aptitude": "aptitude_level",
            "development": "development_level",
            "ai_tech": "ai_tech_level",
            "core_cs": "dsa_level",
            "communication": "communication_level",
        }.get(track_slug)
        if level_key:
            assess = dict(profile.skill_assessment or {})
            assess[level_key] = payload.level
            profile.skill_assessment = assess

    db.commit()
    return get_track_detail(db, user, track_slug)


def update_enabled_tracks(
    db: Session,
    user: User,
    enabled_tracks: list[str],
) -> PreparationOverviewResponse:
    profile = get_or_create_student_profile(db, user)
    profile.enabled_tracks = _sanitize_tracks(enabled_tracks)
    db.commit()
    return get_preparation_overview(db, user)


def _sync_matching_dashboard_tasks(
    db: Session,
    user_id: int,
    *,
    title: str | None = None,
    resource_url: str | None = None,
    now: datetime,
) -> int:
    """Marks matching pending Today's Preparation Plan tasks completed when progress is logged in My Preparation."""
    today = date.today()
    pending_today = list(
        db.scalars(
            select(DailyTask).where(
                DailyTask.user_id == user_id,
                DailyTask.due_date == today,
                DailyTask.status == "pending",
                DailyTask.completed.is_(False),
            )
        ).all()
    )
    norm_title = _normalize_title(title) if title else ""
    norm_url = (resource_url or "").strip().rstrip("/").lower()

    synced = 0
    for task in pending_today:
        task_url = (task.resource_url or "").strip().rstrip("/").lower()
        task_title = _normalize_title(task.title.replace("Revise:", ""))
        if (norm_url and task_url == norm_url) or (norm_title and task_title == norm_title):
            task.completed = True
            task.status = "completed"
            task.completed_at = now
            synced += 1
    return synced


def toggle_topic_resource(
    db: Session,
    user: User,
    payload: ToggleResourceRequest,
) -> ToggleResourceResponse:
    entry = RESOURCES_BY_KEY.get(payload.resource_key)
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Resource '{payload.resource_key}' not found in curriculum catalogue.",
        )
    topic, res = entry
    if topic.track_slug != payload.track_slug or topic.slug != payload.topic_slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resource does not match the specified track and topic.",
        )

    now = datetime.now(timezone.utc)
    existing = db.scalar(
        select(TopicResourceProgress).where(
            TopicResourceProgress.user_id == user.id,
            TopicResourceProgress.track_slug == payload.track_slug,
            TopicResourceProgress.topic_slug == payload.topic_slug,
            TopicResourceProgress.resource_key == payload.resource_key,
        )
    )

    next_rev = (
        now + timedelta(days=payload.schedule_revision_days)
        if payload.schedule_revision_days
        else (now + timedelta(days=14) if payload.completed else None)
    )

    if existing is None:
        existing = TopicResourceProgress(
            user_id=user.id,
            track_slug=payload.track_slug,
            topic_slug=payload.topic_slug,
            resource_key=payload.resource_key,
            resource_type=res.resource_type,
            completed=payload.completed,
            completed_at=now if payload.completed else None,
            notes=payload.notes,
            next_revision_at=next_rev,
        )
        db.add(existing)
    else:
        existing.completed = payload.completed
        existing.completed_at = now if payload.completed else None
        if payload.notes is not None:
            existing.notes = payload.notes
        existing.next_revision_at = next_rev

    synced_tasks = 0
    if payload.completed:
        db.add(
            Activity(
                user_id=user.id,
                activity_type="resource-completed",
                label=f"Completed {res.title} ({topic.title})",
            )
        )
        synced_tasks = _sync_matching_dashboard_tasks(
            db,
            user.id,
            title=res.title,
            resource_url=res.url,
            now=now,
        )

    db.commit()

    state = _load_user_preparation_state(db, user.id)
    mastery, _, _, _ = _evaluate_topic_mastery(topic, state, now)

    return ToggleResourceResponse(
        resource_key=res.key,
        topic_slug=topic.slug,
        completed=existing.completed,
        next_revision_at=existing.next_revision_at,
        topic_mastery=mastery,
        dashboard_tasks_synced=synced_tasks,
    )


def record_coding_attempt(
    db: Session,
    user: User,
    payload: RecordCodingAttemptRequest,
) -> RecordCodingAttemptResponse:
    spec = PROBLEMS_BY_KEY.get(payload.problem_key)
    if spec is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Curated coding problem '{payload.problem_key}' not found.",
        )

    now = datetime.now(timezone.utc)
    prior_attempts = list(
        db.scalars(
            select(CodingProblemAttempt)
            .where(
                CodingProblemAttempt.user_id == user.id,
                CodingProblemAttempt.problem_key == spec.problem_key,
            )
            .order_by(CodingProblemAttempt.attempt_number.asc())
        ).all()
    )

    was_already_solved = any(
        a.attempt_status in SOLVED_ATTEMPT_STATUSES for a in prior_attempts
    )
    prior_independent_count = sum(
        1 for a in prior_attempts if a.attempt_status == "solved_independently"
    )
    attempt_number = len(prior_attempts) + 1

    # Sync / upsert corresponding DSAProblem row without creating duplicates
    existing_dsa = db.scalar(
        select(DSAProblem).where(
            DSAProblem.user_id == user.id,
            DSAProblem.title.ilike(spec.title),
        )
    )
    if existing_dsa and existing_dsa.status == "Solved":
        was_already_solved = True

    next_rev, schedule_note = _compute_revision_schedule(
        payload.attempt_status,
        prior_independent_count,
        now,
    )

    dsa_status = (
        "Solved"
        if payload.attempt_status in SOLVED_ATTEMPT_STATUSES
        else ("Revision" if payload.attempt_status == "needs_revision" else "Attempted")
    )
    confidence_val = (
        5
        if payload.attempt_status == "solved_independently"
        else (3 if payload.attempt_status == "solved_with_hints" else 2)
    )

    if existing_dsa is None:
        existing_dsa = DSAProblem(
            user_id=user.id,
            title=spec.title,
            topic=spec.topic_name,
            difficulty=spec.difficulty,
            status=dsa_status,
            problem_link=spec.url,
            notes=payload.notes,
            revision_count=1 if payload.attempt_status in SOLVED_ATTEMPT_STATUSES else 0,
            last_revised_at=now,
            next_revision_at=next_rev,
            confidence_level=confidence_val,
        )
        db.add(existing_dsa)
        db.flush()
    else:
        # Never downgrade an already-solved problem's unique status unless explicitly marked for revision
        if dsa_status == "Solved" or existing_dsa.status != "Solved":
            existing_dsa.status = dsa_status
        elif payload.attempt_status == "needs_revision":
            existing_dsa.status = "Revision"
        existing_dsa.problem_link = existing_dsa.problem_link or spec.url
        if payload.notes:
            existing_dsa.notes = payload.notes
        existing_dsa.revision_count = (existing_dsa.revision_count or 0) + 1
        existing_dsa.last_revised_at = now
        existing_dsa.next_revision_at = next_rev
        existing_dsa.confidence_level = confidence_val

    unique_solved_incremented = (
        payload.attempt_status in SOLVED_ATTEMPT_STATUSES and not was_already_solved
    )
    if unique_solved_incremented:
        existing_comp = db.scalar(
            select(DSACompletion).where(DSACompletion.problem_id == existing_dsa.id)
        )
        if existing_comp is None:
            db.add(
                DSACompletion(
                    user_id=user.id,
                    problem_id=existing_dsa.id,
                    completed_at=now,
                )
            )

    attempt = CodingProblemAttempt(
        user_id=user.id,
        problem_key=spec.problem_key,
        dsa_problem_id=existing_dsa.id,
        problem_title=spec.title,
        platform=spec.platform,
        platform_problem_id=spec.platform_problem_id,
        topic_slug=spec.topic_slug,
        topic_name=spec.topic_name,
        difficulty=spec.difficulty,
        problem_url=spec.url,
        attempt_status=payload.attempt_status,
        attempt_number=attempt_number,
        time_spent_minutes=payload.time_spent_minutes,
        assistance_required=payload.assistance_required,
        personal_difficulty=payload.personal_difficulty,
        approach_used=payload.approach_used,
        notes=payload.notes,
        attempted_at=now,
        next_revision_at=next_rev,
    )
    db.add(attempt)

    # Record honest activity log entry
    act_type = (
        "problem-solved"
        if payload.attempt_status in SOLVED_ATTEMPT_STATUSES
        else "dsa-revision-completed"
    )
    status_label = payload.attempt_status.replace("_", " ")
    db.add(
        Activity(
            user_id=user.id,
            activity_type=act_type,
            label=f"Attempt #{attempt_number}: {spec.title} ({status_label})",
        )
    )

    synced_tasks = 0
    if payload.attempt_status in SOLVED_ATTEMPT_STATUSES:
        synced_tasks = _sync_matching_dashboard_tasks(
            db,
            user.id,
            title=spec.title,
            resource_url=spec.url,
            now=now,
        )

    # Update student's current DSA focus topic to this topic cleanly
    profile = get_or_create_student_profile(db, user)
    focus_map = dict(profile.track_focus_topics or {})
    focus_map["dsa"] = spec.topic_slug
    profile.track_focus_topics = focus_map

    db.commit()
    db.refresh(attempt)

    state = _load_user_preparation_state(db, user.id)
    topic = TOPICS_BY_SLUG[spec.topic_slug]
    mastery, _, _, _ = _evaluate_topic_mastery(topic, state, now)

    prereq_rec: str | None = None
    easier_rec: EasierProblemRecommendation | None = None
    if payload.attempt_status == "attempted_unable":
        solved_keys = {
            k
            for k, att_list in state["attempts_by_key"].items()
            if any(a.attempt_status in SOLVED_ATTEMPT_STATUSES for a in att_list)
        }
        prereq_rec, easier_rec = _find_easier_recommendation(spec, solved_keys)

    return RecordCodingAttemptResponse(
        attempt=CodingAttemptRecordResponse(
            id=attempt.id,
            problem_key=attempt.problem_key,
            problem_title=attempt.problem_title,
            platform=attempt.platform,
            topic_slug=attempt.topic_slug,
            difficulty=attempt.difficulty,
            attempt_status=attempt.attempt_status,
            attempt_number=attempt.attempt_number,
            time_spent_minutes=attempt.time_spent_minutes,
            assistance_required=attempt.assistance_required,
            personal_difficulty=attempt.personal_difficulty,
            approach_used=attempt.approach_used,
            notes=attempt.notes,
            attempted_at=attempt.attempted_at,
            next_revision_at=attempt.next_revision_at,
        ),
        topic_mastery=mastery,
        revision_schedule_note=schedule_note,
        prerequisite_recommendation=prereq_rec,
        easier_problem_recommendation=easier_rec,
        unique_solved_incremented=unique_solved_incremented,
        dashboard_tasks_synced=synced_tasks,
    )


def get_problem_attempt_history(
    db: Session,
    user: User,
    problem_key: str,
) -> list[CodingAttemptRecordResponse]:
    rows = list(
        db.scalars(
            select(CodingProblemAttempt)
            .where(
                CodingProblemAttempt.user_id == user.id,
                CodingProblemAttempt.problem_key == problem_key,
            )
            .order_by(CodingProblemAttempt.attempt_number.desc())
        ).all()
    )
    return [
        CodingAttemptRecordResponse(
            id=r.id,
            problem_key=r.problem_key,
            problem_title=r.problem_title,
            platform=r.platform,
            topic_slug=r.topic_slug,
            difficulty=r.difficulty,
            attempt_status=r.attempt_status,
            attempt_number=r.attempt_number,
            time_spent_minutes=r.time_spent_minutes,
            assistance_required=r.assistance_required,
            personal_difficulty=r.personal_difficulty,
            approach_used=r.approach_used,
            notes=r.notes,
            attempted_at=r.attempted_at,
            next_revision_at=r.next_revision_at,
        )
        for r in rows
    ]


def create_development_milestone(
    db: Session,
    user: User,
    payload: DevelopmentMilestoneCreateRequest,
) -> DevelopmentMilestoneResponse:
    if payload.topic_slug not in TOPICS_BY_SLUG or TOPICS_BY_SLUG[payload.topic_slug].track_slug != "development":
        raise HTTPException(status_code=400, detail="Invalid development topic slug.")
    now = datetime.now(timezone.utc)
    ms = DevelopmentMilestone(
        user_id=user.id,
        topic_slug=payload.topic_slug,
        project_name=payload.project_name,
        milestone_title=payload.milestone_title,
        repository_url=str(payload.repository_url) if payload.repository_url else None,
        status=payload.status,
        notes=payload.notes,
        completed_at=now if payload.status == "completed" else None,
    )
    db.add(ms)
    db.add(
        Activity(
            user_id=user.id,
            activity_type="milestone-completed" if payload.status == "completed" else "portfolio-updated",
            label=f"Project milestone: {payload.project_name} — {payload.milestone_title}",
        )
    )
    db.commit()
    db.refresh(ms)
    return DevelopmentMilestoneResponse(
        id=ms.id,
        topic_slug=ms.topic_slug,
        project_name=ms.project_name,
        milestone_title=ms.milestone_title,
        repository_url=ms.repository_url,
        status=ms.status,
        notes=ms.notes,
        completed_at=ms.completed_at,
        created_at=ms.created_at,
    )


def update_development_milestone(
    db: Session,
    user: User,
    milestone_id: int,
    payload: DevelopmentMilestoneUpdateRequest,
) -> DevelopmentMilestoneResponse:
    ms = db.scalar(
        select(DevelopmentMilestone).where(
            DevelopmentMilestone.id == milestone_id,
            DevelopmentMilestone.user_id == user.id,
        )
    )
    if ms is None:
        raise HTTPException(status_code=404, detail="Development milestone not found.")
    now = datetime.now(timezone.utc)
    if payload.status is not None:
        was_completed = ms.status == "completed"
        ms.status = payload.status
        ms.completed_at = now if payload.status == "completed" else None
        if payload.status == "completed" and not was_completed:
            db.add(
                Activity(
                    user_id=user.id,
                    activity_type="milestone-completed",
                    label=f"Completed milestone: {ms.project_name} — {ms.milestone_title}",
                )
            )
    if payload.repository_url is not None:
        ms.repository_url = str(payload.repository_url)
    if payload.notes is not None:
        ms.notes = payload.notes

    db.commit()
    db.refresh(ms)
    return DevelopmentMilestoneResponse(
        id=ms.id,
        topic_slug=ms.topic_slug,
        project_name=ms.project_name,
        milestone_title=ms.milestone_title,
        repository_url=ms.repository_url,
        status=ms.status,
        notes=ms.notes,
        completed_at=ms.completed_at,
        created_at=ms.created_at,
    )


def delete_development_milestone(db: Session, user: User, milestone_id: int) -> None:
    ms = db.scalar(
        select(DevelopmentMilestone).where(
            DevelopmentMilestone.id == milestone_id,
            DevelopmentMilestone.user_id == user.id,
        )
    )
    if ms is None:
        raise HTTPException(status_code=404, detail="Development milestone not found.")
    db.delete(ms)
    db.commit()


def create_communication_session(
    db: Session,
    user: User,
    payload: CommunicationSessionCreateRequest,
) -> CommunicationSessionResponse:
    if payload.topic_slug not in TOPICS_BY_SLUG or TOPICS_BY_SLUG[payload.topic_slug].track_slug != "communication":
        raise HTTPException(status_code=400, detail="Invalid communication topic slug.")
    now = datetime.now(timezone.utc)
    sess = CommunicationSession(
        user_id=user.id,
        topic_slug=payload.topic_slug,
        prompt_title=payload.prompt_title,
        duration_minutes=payload.duration_minutes,
        confidence_rating=payload.confidence_rating,
        improvement_notes=payload.improvement_notes,
        practiced_at=now,
    )
    db.add(sess)
    db.add(
        Activity(
            user_id=user.id,
            activity_type="task-completed",
            label=f"Communication practice: {payload.prompt_title}",
        )
    )
    db.commit()
    db.refresh(sess)
    return CommunicationSessionResponse(
        id=sess.id,
        topic_slug=sess.topic_slug,
        prompt_title=sess.prompt_title,
        duration_minutes=sess.duration_minutes,
        confidence_rating=sess.confidence_rating,
        improvement_notes=sess.improvement_notes,
        practiced_at=sess.practiced_at,
    )


def _collect_deduplicated_revisions(
    state: dict,
    now: datetime,
) -> list[PendingRevisionEntry]:
    entries: list[PendingRevisionEntry] = []
    seen_titles: set[str] = set()

    # 1. From granular coding attempts (latest attempt per unique problem_key)
    for prob_key, att_list in state["attempts_by_key"].items():
        latest = att_list[-1]
        norm_title = _normalize_title(latest.problem_title)
        needs_rev = latest.attempt_status in (
            "needs_revision",
            "attempted_unable",
            "solved_after_solution",
            "solved_with_hints",
        ) or (latest.next_revision_at is not None and latest.next_revision_at <= now + timedelta(days=7))
        if not needs_rev:
            continue
        if latest.next_revision_at and latest.next_revision_at <= now:
            urgency = "Overdue"
        elif latest.next_revision_at and latest.next_revision_at.date() == now.date():
            urgency = "Due today"
        else:
            urgency = "Upcoming"
        reason_map = {
            "attempted_unable": "Previous attempt was unable to solve — review prerequisites & retry",
            "solved_after_solution": "Solved after viewing solution — reattempt independently",
            "solved_with_hints": "Solved with hints — verify independent recall",
            "needs_revision": "Explicitly marked for revision",
            "solved_independently": "Scheduled spaced-repetition retention check",
        }
        entries.append(
            PendingRevisionEntry(
                source_type="coding_attempt",
                key=prob_key,
                title=latest.problem_title,
                track_slug="dsa",
                topic_slug=latest.topic_slug,
                topic_name=latest.topic_name,
                difficulty=latest.difficulty,
                platform=latest.platform,
                url=latest.problem_url,
                urgency=urgency,
                reason=reason_map.get(latest.attempt_status, "Scheduled revision"),
                next_revision_at=latest.next_revision_at,
            )
        )
        seen_titles.add(norm_title)

    # 2. From legacy DSAProblem records not already represented above
    for prob in state["dsa_problems"]:
        norm_title = _normalize_title(prob.title)
        if norm_title in seen_titles:
            continue
        if prob.status == "Revision" or (
            prob.next_revision_at is not None and prob.next_revision_at <= now + timedelta(days=7)
        ):
            if prob.next_revision_at and prob.next_revision_at <= now:
                urgency = "Overdue"
            elif prob.next_revision_at and prob.next_revision_at.date() == now.date():
                urgency = "Due today"
            else:
                urgency = "Upcoming"
            spec = PROBLEMS_BY_TITLE_LOWER.get(norm_title)
            entries.append(
                PendingRevisionEntry(
                    source_type="dsa_problem",
                    key=spec.problem_key if spec else f"dsa-problem-{prob.id}",
                    title=prob.title,
                    track_slug="dsa",
                    topic_slug=spec.topic_slug if spec else "dsa-arrays",
                    topic_name=prob.topic,
                    difficulty=prob.difficulty,
                    platform=spec.platform if spec else "LeetCode",
                    url=prob.problem_link,
                    urgency=urgency,
                    reason="Scheduled revision from DSA Tracker",
                    next_revision_at=prob.next_revision_at,
                )
            )
            seen_titles.add(norm_title)

    # 3. From topic learning resources with scheduled revisions due within 3 days
    for prog in state["resources"]:
        if prog.next_revision_at and prog.next_revision_at <= now + timedelta(days=3):
            res_entry = RESOURCES_BY_KEY.get(prog.resource_key)
            if not res_entry:
                continue
            topic, res = res_entry
            urgency = "Overdue" if prog.next_revision_at <= now else "Upcoming"
            entries.append(
                PendingRevisionEntry(
                    source_type="topic_resource",
                    key=prog.resource_key,
                    title=res.title,
                    track_slug=topic.track_slug,
                    topic_slug=topic.slug,
                    topic_name=topic.title,
                    difficulty=topic.level_band,
                    platform=res.platform,
                    url=res.url,
                    urgency=urgency,
                    reason=f"Scheduled {topic.title} concept/exercise revision",
                    next_revision_at=prog.next_revision_at,
                )
            )

    urgency_rank = {"Overdue": 0, "Due today": 1, "Upcoming": 2}
    entries.sort(
        key=lambda e: (
            urgency_rank.get(e.urgency, 3),
            e.next_revision_at or (now + timedelta(days=30)),
            e.title,
        )
    )
    return entries


def build_unified_progress(db: Session, user: User) -> UnifiedProgressResponse:
    now = datetime.now(timezone.utc)
    profile = get_or_create_student_profile(db, user)
    state = _load_user_preparation_state(db, user.id)

    track_progress: list[TrackSummaryResponse] = []
    enabled_scores: list[int] = []
    dsa_mastery_rows: list[dict] = []
    weak_topics: list[dict] = []

    for track in ALL_TRACKS:
        summary, masteries, _ = _build_track_summary(track, profile, state, now)
        track_progress.append(summary)
        if summary.enabled:
            enabled_scores.append(summary.completion_percent)

        if track.slug == "dsa":
            for topic in track.topics:
                m = masteries[topic.slug]
                dsa_mastery_rows.append(
                    {
                        "slug": topic.slug,
                        "order": topic.order,
                        "title": topic.title,
                        "level_band": topic.level_band,
                        "classification": m.classification,
                        "score": m.score,
                        "concept_score": m.concept_score,
                        "independent_solving_score": m.independent_solving_score,
                        "difficulty_coverage_score": m.difficulty_coverage_score,
                        "revision_score": m.revision_score,
                        "explanation": m.explanation,
                    }
                )
                if m.classification in ("Needs revision", "Learning") or (
                    m.classification == "Practising" and m.score < 60
                ):
                    weak_topics.append(
                        {
                            "track_slug": "dsa",
                            "topic_slug": topic.slug,
                            "title": topic.title,
                            "classification": m.classification,
                            "score": m.score,
                            "reason": m.explanation,
                        }
                    )

    overall_pct = round(sum(enabled_scores) / len(enabled_scores)) if enabled_scores else 0

    # Unique coding problem statistics (strictly ZERO double counting!)
    unique_solved_titles: set[str] = set()
    independent_titles: set[str] = set()
    assisted_titles: set[str] = set()
    needs_rev_titles: set[str] = set()

    for _, att_list in state["attempts_by_key"].items():
        latest = att_list[-1]
        norm = _normalize_title(latest.problem_title)
        ever_solved = any(a.attempt_status in SOLVED_ATTEMPT_STATUSES for a in att_list)
        if ever_solved:
            unique_solved_titles.add(norm)
            if latest.attempt_status == "solved_independently":
                independent_titles.add(norm)
            elif latest.attempt_status in ASSISTED_ATTEMPT_STATUSES:
                assisted_titles.add(norm)
            else:
                needs_rev_titles.add(norm)
        elif latest.attempt_status in ("needs_revision", "attempted_unable"):
            needs_rev_titles.add(norm)

    for prob in state["dsa_problems"]:
        norm = _normalize_title(prob.title)
        if norm in unique_solved_titles or norm in needs_rev_titles:
            continue
        if prob.status == "Solved":
            unique_solved_titles.add(norm)
            independent_titles.add(norm)
        elif prob.status == "Revision":
            needs_rev_titles.add(norm)

    pending_revisions = _collect_deduplicated_revisions(state, now)

    # Activity consistency (last 7 days + current streak)
    seven_days_ago = now - timedelta(days=7)
    recent_acts = list(
        db.scalars(
            select(Activity)
            .where(Activity.user_id == user.id)
            .order_by(Activity.created_at.desc())
            .limit(300)
        ).all()
    )
    weekly_count = sum(1 for a in recent_acts if a.created_at >= seven_days_ago)
    active_dates = {a.created_at.date() for a in recent_acts}
    active_days_7 = sum(
        1 for offset in range(7) if (date.today() - timedelta(days=offset)) in active_dates
    )
    streak = 0
    cursor = date.today()
    while cursor in active_dates:
        streak += 1
        cursor -= timedelta(days=1)

    # External coding profiles (strictly separated from manually logged problems!)
    coding_profiles = list(
        db.scalars(
            select(CodingProfile).where(CodingProfile.user_id == user.id)
        ).all()
    )
    profile_url_templates = {
        "leetcode": "https://leetcode.com/u/{username}/",
        "hackerrank": "https://www.hackerrank.com/profile/{username}",
        "geeksforgeeks": "https://www.geeksforgeeks.org/user/{username}/",
    }
    ext_items: list[ExternalProfileComparisonItem] = []
    for cp in coding_profiles:
        limitation = (
            "Public LeetCode GraphQL aggregate count only — does not verify ownership or establish per-topic mastery."
            if cp.platform == "leetcode"
            else "Public profile link + manual tracking only (no official public stats API)."
        )
        ext_items.append(
            ExternalProfileComparisonItem(
                platform=cp.platform,
                username=cp.username,
                sync_mode=cp.sync_mode,
                last_sync_status=cp.last_sync_status,
                total_solved=cp.total_solved,
                last_synced=cp.last_synced,
                profile_url=profile_url_templates.get(
                    cp.platform, "https://leetcode.com/u/{username}/"
                ).format(username=cp.username),
                limitation_note=limitation,
            )
        )

    dev_done = sum(1 for m in state["milestones"] if m.status == "completed")

    return UnifiedProgressResponse(
        overall_roadmap_completion_percent=overall_pct,
        track_progress=track_progress,
        unique_coding_problems_solved=len(unique_solved_titles),
        independently_solved_count=len(independent_titles),
        assisted_solutions_count=len(assisted_titles),
        needs_revision_count=len(needs_rev_titles),
        total_coding_attempts=len(state["attempts"]),
        dsa_topic_mastery=dsa_mastery_rows,
        weak_topics=weak_topics,
        pending_revisions=pending_revisions,
        weekly_activity_count_7d=weekly_count,
        active_days_last_7=active_days_7,
        current_streak_days=streak,
        development_milestones_completed=dev_done,
        communication_sessions_logged=len(state["comm_sessions"]),
        manually_logged_summary=(
            f"{len(unique_solved_titles)} unique problem(s) logged in PlacementPath "
            f"({len(independent_titles)} independent, {len(assisted_titles)} assisted, "
            f"{len(state['attempts'])} total granular attempt(s))."
        ),
        external_profiles=ext_items,
        external_sync_disclaimer=(
            "External coding platform totals are displayed separately from PlacementPath logs "
            "to prevent double counting. Aggregate external solved counts never claim topic mastery."
        ),
        mastery_methodology=MASTERY_METHODOLOGY_TEXT,
    )


def build_mentor_preparation_context(
    db: Session,
    user: User,
) -> MentorPreparationContextResponse:
    """Structured student preparation context prepared cleanly for Phase 5 AI Mentor."""
    profile = get_or_create_student_profile(db, user)
    progress = build_unified_progress(db, user)
    provider = get_provider_status()

    recent_attempts = list(
        db.scalars(
            select(CodingProblemAttempt)
            .where(CodingProblemAttempt.user_id == user.id)
            .order_by(CodingProblemAttempt.attempted_at.desc())
            .limit(10)
        ).all()
    )
    recent_acts = list(
        db.scalars(
            select(Activity.label)
            .where(Activity.user_id == user.id)
            .order_by(Activity.created_at.desc())
            .limit(10)
        ).all()
    )

    return MentorPreparationContextResponse(
        target_role=user.target_role,
        daily_study_minutes=profile.daily_study_minutes,
        enabled_tracks=_sanitize_tracks(profile.enabled_tracks),
        track_focus_topics=dict(profile.track_focus_topics or {}),
        topic_progress_summary=progress.dsa_topic_mastery,
        recent_coding_attempts=[
            CodingAttemptRecordResponse(
                id=a.id,
                problem_key=a.problem_key,
                problem_title=a.problem_title,
                platform=a.platform,
                topic_slug=a.topic_slug,
                difficulty=a.difficulty,
                attempt_status=a.attempt_status,
                attempt_number=a.attempt_number,
                time_spent_minutes=a.time_spent_minutes,
                assistance_required=a.assistance_required,
                personal_difficulty=a.personal_difficulty,
                approach_used=a.approach_used,
                notes=a.notes,
                attempted_at=a.attempted_at,
                next_revision_at=a.next_revision_at,
            )
            for a in recent_attempts
        ],
        weak_topics=progress.weak_topics,
        pending_revisions=progress.pending_revisions[:10],
        recent_activity_labels=recent_acts,
        provider_mode=provider.active_provider,
        deterministic_planning_ready=True,
    )
