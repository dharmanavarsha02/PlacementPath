from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.career import InterviewQuestionAttempt, ResumeBuilderVersion
from app.models.coding_profile import CodingProfile
from app.models.job_opportunity import SavedOpportunity
from app.models.portfolio import Certification, Portfolio
from app.models.preparation import CodingProblemAttempt, CommunicationSession, DevelopmentMilestone, TopicResourceProgress
from app.models.readiness_snapshot import ReadinessSnapshot
from app.models.resume_analysis import ResumeAnalysis
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.schemas.readiness import (
    PillarMetricItem,
    PlacementReadinessResponse,
    ReadinessHistoryPoint,
    ReadinessPillarItem,
    ReadinessRecommendationItem,
)
from app.services.ai_assistant_service import (
    ROLE_SKILL_BENCHMARKS,
    analyze_skill_gaps,
    build_student_context,
    resolve_role_key,
)
from app.services.dsa_analytics_service import CORE_PLACEMENT_TOPICS
from app.services.interview_prep_service import build_interview_analytics


FORMULA_SUMMARY = (
    "Placement Readiness Score = 25% DSA Preparation + 15% Technical Skills + "
    "15% Coding Consistency + 15% Interview Preparation + 15% Resume Readiness + "
    "10% Project Portfolio + 5% Application Activity."
)

READINESS_DISCLAIMER = (
    "This Placement Readiness Score is an explainable preparation indicator calculated strictly from "
    "your recorded activity in PlacementPath. It helps identify preparation gaps and does not predict "
    "or guarantee actual campus or off-campus placement outcomes."
)

STUDY_BANK_REFERENCE_TOTAL = 12


def _clamp(value: float) -> int:
    return max(0, min(100, round(value)))


def _pillar_status(score: int) -> str:
    if score >= 75:
        return "Strong"
    if score >= 50:
        return "Developing"
    if score >= 25:
        return "Needs Focus"
    return "Not Started"


def _readiness_band(overall: int) -> str:
    if overall >= 80:
        return "Placement-Ready Momentum"
    if overall >= 60:
        return "Interview-Capable"
    if overall >= 35:
        return "Building Foundation"
    return "Getting Started"


def _upsert_daily_snapshot(
    db: Session,
    user_id: int,
    target_role: str,
    overall_score: int,
    band: str,
    pillar_scores: dict[str, int],
) -> ReadinessSnapshot:
    today = date.today()
    existing = db.scalar(
        select(ReadinessSnapshot).where(
            ReadinessSnapshot.user_id == user_id,
            ReadinessSnapshot.snapshot_date == today,
        )
    )
    if existing is not None:
        existing.target_role = target_role
        existing.overall_score = overall_score
        existing.readiness_band = band
        existing.pillar_scores = pillar_scores
        db.flush()
        return existing

    snap = ReadinessSnapshot(
        user_id=user_id,
        snapshot_date=today,
        target_role=target_role,
        overall_score=overall_score,
        readiness_band=band,
        pillar_scores=pillar_scores,
    )
    db.add(snap)
    db.flush()
    return snap


def compute_placement_readiness(
    db: Session,
    user: User,
    role_override: str | None = None,
    persist_snapshot: bool = True,
) -> PlacementReadinessResponse:
    ctx = build_student_context(db, user)
    target_role = resolve_role_key(role_override or ctx.target_role)
    dsa = ctx.dsa
    skill_gaps = analyze_skill_gaps(ctx, role_override=target_role)
    interviews = build_interview_analytics(db, user)

    portfolio = db.scalar(select(Portfolio).where(Portfolio.user_id == user.id))
    certifications_count = len(
        db.scalars(select(Certification).where(Certification.user_id == user.id)).all()
    )
    coding_profiles = list(
        db.scalars(select(CodingProfile).where(CodingProfile.user_id == user.id)).all()
    )
    latest_resume = db.scalar(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.user_id == user.id)
        .order_by(ResumeAnalysis.version_number.desc(), ResumeAnalysis.id.desc())
        .limit(1)
    )
    saved_opportunities_count = len(
        db.scalars(
            select(SavedOpportunity).where(SavedOpportunity.user_id == user.id)
        ).all()
    )
    student_profile = db.scalar(
        select(StudentProfile).where(StudentProfile.user_id == user.id)
    )
    enabled_tracks = set(
        student_profile.enabled_tracks
        if (student_profile and student_profile.enabled_tracks)
        else ["dsa", "aptitude", "development", "ai_tech", "core_cs", "communication"]
    )
    coding_attempts = list(
        db.scalars(
            select(CodingProblemAttempt).where(CodingProblemAttempt.user_id == user.id)
        ).all()
    )
    indep_solved_keys = {
        a.problem_key for a in coding_attempts if a.attempt_status == "solved_independently"
    }
    assisted_solved_keys = {
        a.problem_key
        for a in coding_attempts
        if a.attempt_status in ("solved_with_hints", "solved_after_solution")
        and a.problem_key not in indep_solved_keys
    }
    core_cs_done = len(
        db.scalars(
            select(TopicResourceProgress).where(
                TopicResourceProgress.user_id == user.id,
                TopicResourceProgress.track_slug == "core_cs",
                TopicResourceProgress.completed.is_(True),
            )
        ).all()
    )
    dev_milestones_done = len(
        db.scalars(
            select(DevelopmentMilestone).where(
                DevelopmentMilestone.user_id == user.id,
                DevelopmentMilestone.status == "completed",
            )
        ).all()
    )
    comm_sessions_count = len(
        db.scalars(
            select(CommunicationSession).where(CommunicationSession.user_id == user.id)
        ).all()
    )
    resume_builder_versions = list(
        db.scalars(
            select(ResumeBuilderVersion).where(ResumeBuilderVersion.user_id == user.id)
        ).all()
    )
    studio_attempts = list(
        db.scalars(
            select(InterviewQuestionAttempt).where(InterviewQuestionAttempt.user_id == user.id)
        ).all()
    )

    # --------------------------------------------------
    # 1. DSA Preparation (25% base weight; includes independent Phase 4 solving)
    # --------------------------------------------------
    effective_solved = max(dsa.solved_count, dsa.external_profiles_solved, len(indep_solved_keys) + len(assisted_solved_keys))
    target_total = max(1, dsa.targets.total_target)
    volume_score = min(100.0, (effective_solved / target_total) * 100.0)
    indep_ratio_bonus = (
        min(10.0, (len(indep_solved_keys) / max(1, len(indep_solved_keys) + len(assisted_solved_keys))) * 10.0)
        if (indep_solved_keys or assisted_solved_keys)
        else 0.0
    )

    core_total = len(CORE_PLACEMENT_TOPICS)
    covered_core = max(0, core_total - len(dsa.uncovered_core_topics))
    topic_coverage_score = (covered_core / core_total) * 100.0 if core_total else 0.0

    medium_solved = sum(
        d.solved for d in dsa.difficulty_analysis if d.difficulty == "Medium"
    )
    hard_solved = sum(
        d.solved for d in dsa.difficulty_analysis if d.difficulty == "Hard"
    )
    if dsa.solved_count > 0:
        mh_share = (medium_solved + hard_solved) / dsa.solved_count
        difficulty_score = min(100.0, (mh_share / 0.50) * 100.0)
    elif dsa.external_profiles_solved > 0:
        # Credit partial difficulty readiness if external LeetCode profile has solved count
        ext_mh = sum(cp.medium_solved + cp.hard_solved for cp in coding_profiles)
        mh_share = ext_mh / dsa.external_profiles_solved
        difficulty_score = min(100.0, (mh_share / 0.50) * 100.0)
    else:
        difficulty_score = 0.0

    dsa_score = _clamp(0.50 * volume_score + 0.30 * topic_coverage_score + 0.20 * difficulty_score + indep_ratio_bonus)
    dsa_pillar = ReadinessPillarItem(
        key="dsa",
        name="DSA Preparation",
        weight_percent=25,
        score=dsa_score,
        weighted_contribution=round(dsa_score * 0.25, 1),
        status=_pillar_status(dsa_score),
        summary=(
            f"{effective_solved} solved vs. {target_total} goal · "
            f"{covered_core}/{core_total} core topics covered · "
            f"{dsa.due_revisions_count} revision(s) due."
        ),
        formula="50% Solved Volume vs. Target + 30% Core Topic Coverage (11 topics) + 20% Medium/Hard Share (target ≥50%).",
        metrics=[
            PillarMetricItem(label="Tracker Solved", value=str(dsa.solved_count)),
            PillarMetricItem(label="External Solved", value=str(dsa.external_profiles_solved)),
            PillarMetricItem(label="Core Topics", value=f"{covered_core}/{core_total}"),
            PillarMetricItem(label="Due Revisions", value=str(dsa.due_revisions_count)),
        ],
        target_page="DSA Analytics",
        action_label="Open DSA Analytics",
    )

    # --------------------------------------------------
    # 2. Technical Skills (15%)
    # --------------------------------------------------
    role_skills_total = max(1, len(skill_gaps.skills))
    benchmark_coverage = (
        (skill_gaps.strong_count + 0.5 * skill_gaps.needs_improvement_count)
        / role_skills_total
    ) * 100.0
    avg_proficiency = float(ctx.snapshot.avg_skill_proficiency)
    skills_score = _clamp(0.60 * benchmark_coverage + 0.40 * avg_proficiency)
    skills_pillar = ReadinessPillarItem(
        key="skills",
        name="Technical Skills",
        weight_percent=15,
        score=skills_score,
        weighted_contribution=round(skills_score * 0.15, 1),
        status=_pillar_status(skills_score),
        summary=(
            f"{skill_gaps.strong_count}/{role_skills_total} {target_role} skills strong · "
            f"{skill_gaps.missing_count} missing · avg proficiency {ctx.snapshot.avg_skill_proficiency}%."
        ),
        formula="60% Target-Role Skill Benchmark Coverage (Strong=1.0, Developing=0.5) + 40% Average Tracked Skill Proficiency.",
        metrics=[
            PillarMetricItem(label="Tracked Skills", value=str(ctx.snapshot.skills_total)),
            PillarMetricItem(label="Role Strong", value=f"{skill_gaps.strong_count}/{role_skills_total}"),
            PillarMetricItem(label="Role Missing", value=str(skill_gaps.missing_count)),
            PillarMetricItem(label="Avg Proficiency", value=f"{ctx.snapshot.avg_skill_proficiency}%"),
        ],
        target_page="Skills",
        action_label="Update Skills",
    )

    # --------------------------------------------------
    # 3. Coding Consistency (15%)
    # --------------------------------------------------
    cons_base = float(dsa.consistency.consistency_score)
    streak_momentum = min(100.0, dsa.consistency.current_streak_days * 15.0)
    weekly_target = max(1, dsa.targets.weekly_target)
    weekly_adherence = min(100.0, (dsa.consistency.solved_last_7_days / weekly_target) * 100.0)
    consistency_score = _clamp(0.60 * cons_base + 0.25 * streak_momentum + 0.15 * weekly_adherence)
    consistency_pillar = ReadinessPillarItem(
        key="consistency",
        name="Coding Consistency",
        weight_percent=15,
        score=consistency_score,
        weighted_contribution=round(consistency_score * 0.15, 1),
        status=_pillar_status(consistency_score),
        summary=(
            f"{dsa.consistency.active_days_last_30}/30 active days · "
            f"{dsa.consistency.current_streak_days}d current streak · "
            f"{dsa.consistency.solved_last_7_days}/{weekly_target} solved in last 7 days."
        ),
        formula="60% 30-Day Consistency Score + 25% Active Streak Momentum (7d=100%) + 15% Weekly Target Adherence.",
        metrics=[
            PillarMetricItem(label="Active (30d)", value=f"{dsa.consistency.active_days_last_30}/30"),
            PillarMetricItem(label="Current Streak", value=f"{dsa.consistency.current_streak_days}d"),
            PillarMetricItem(label="Longest Streak", value=f"{dsa.consistency.longest_streak_days}d"),
            PillarMetricItem(label="Last 7d Solved", value=f"{dsa.consistency.solved_last_7_days}/{weekly_target}"),
        ],
        target_page="DSA Tracker",
        action_label="Practice DSA",
    )

    # --------------------------------------------------
    # 4. Interview & Communication Preparation (15%)
    # --------------------------------------------------
    study_bank_pct = min(
        100.0,
        (ctx.interview_count / STUDY_BANK_REFERENCE_TOTAL) * 100.0,
    )
    if interviews.completed_sessions > 0 and interviews.overall_average_score is not None:
        session_confidence = min(1.0, interviews.completed_sessions / 2.0)
        mock_component = interviews.overall_average_score * session_confidence
    elif studio_attempts:
        avg_studio = sum((a.score or 60) for a in studio_attempts) / len(studio_attempts)
        mock_component = avg_studio * min(1.0, len(studio_attempts) / 4.0)
    else:
        mock_component = 0.0

    studio_comm_boost = min(20.0, len(studio_attempts) * 4.0 + comm_sessions_count * 4.0 + core_cs_done * 2.5)
    interview_score = _clamp(0.60 * mock_component + 0.25 * study_bank_pct + studio_comm_boost)
    interview_pillar = ReadinessPillarItem(
        key="interviews",
        name="Interview Preparation",
        weight_percent=15,
        score=interview_score,
        weighted_contribution=round(interview_score * 0.15, 1),
        status=_pillar_status(interview_score),
        summary=(
            f"{interviews.completed_sessions} mock session(s) · {len(studio_attempts)} written practice attempt(s) · "
            f"{comm_sessions_count} communication session(s) · {core_cs_done} Core CS resource(s)."
        ),
        formula="60% Mock/Written Interview Score + 25% Study Question Bank + up to 20 pts from Written Studio, Core CS & Communication practice.",
        metrics=[
            PillarMetricItem(label="Mock Sessions", value=str(interviews.completed_sessions)),
            PillarMetricItem(label="Studio Practice", value=str(len(studio_attempts))),
            PillarMetricItem(label="Comm Sessions", value=str(comm_sessions_count)),
            PillarMetricItem(label="Weakest Area", value=interviews.weakest_category or "None yet"),
        ],
        target_page="Interview Preparation",
        action_label="Open Interview Studio",
    )

    # --------------------------------------------------
    # 5. Resume Readiness (15% — credits uploaded PDF, Smart Analyzer, and Resume Builder)
    # --------------------------------------------------
    has_resume = bool(portfolio and portfolio.resume_name)
    has_builder_resume = len(resume_builder_versions) > 0
    if has_resume and latest_resume is not None:
        resume_score = _clamp(20.0 + 0.80 * latest_resume.overall_score)
        resume_summary = (
            f"Resume v{latest_resume.version_number} analyzed ({latest_resume.overall_score}/100) · "
            f"{len(resume_builder_versions)} Resume Builder version(s) · "
            f"{len(latest_resume.missing_skills or [])} missing skill(s)."
        )
    elif has_builder_resume:
        primary_v = resume_builder_versions[0]
        cjson = primary_v.content_json or {}
        completeness_pts = (
            (20 if (cjson.get("personal") or {}).get("full_name") else 0)
            + (20 if cjson.get("education") else 0)
            + (20 if cjson.get("skills") else 0)
            + (25 if cjson.get("projects") else 0)
            + (15 if cjson.get("summary") else 0)
        )
        resume_score = _clamp(completeness_pts * 0.85)
        resume_summary = (
            f"{len(resume_builder_versions)} Resume Builder version(s) saved ('{primary_v.version_name}'). "
            f"Export PDF or run JD Match for deeper alignment feedback."
        )
    elif has_resume:
        resume_score = 30
        resume_summary = (
            f"PDF uploaded ({portfolio.resume_name}), but no Smart Resume Analysis has been run yet."
        )
    else:
        resume_score = 0
        resume_summary = "No resume built or uploaded yet. Use Resume Builder or upload a PDF in My Profile."

    resume_pillar = ReadinessPillarItem(
        key="resume",
        name="Resume Readiness",
        weight_percent=15,
        score=resume_score,
        weighted_contribution=round(resume_score * 0.15, 1),
        status=_pillar_status(resume_score),
        summary=resume_summary,
        formula="20 pts for uploaded PDF + 80% × latest Resume Analysis score, OR Resume Builder section completeness when built in-app.",
        metrics=[
            PillarMetricItem(label="Builder Versions", value=str(len(resume_builder_versions))),
            PillarMetricItem(label="PDF Uploaded", value="Yes" if has_resume else "No"),
            PillarMetricItem(
                label="Analyzer Score",
                value=f"{latest_resume.overall_score}/100" if latest_resume else "—",
            ),
            PillarMetricItem(
                label="Extracted Skills",
                value=str(len(latest_resume.extracted_skills or [])) if latest_resume else "0",
            ),
        ],
        target_page="Resume Analyzer",
        action_label="Open Resume Studio",
    )

    # --------------------------------------------------
    # 6. Project Portfolio (10% — credits Portfolio Projects + completed Dev Milestones)
    # --------------------------------------------------
    effective_projects = ctx.projects_count + min(2, dev_milestones_done)
    projects_component = min(100.0, (effective_projects / 3.0) * 100.0)
    links_score = (50.0 if (portfolio and portfolio.github) else 0.0) + (
        50.0 if (portfolio and portfolio.linkedin) else 0.0
    )
    certs_component = min(100.0, (certifications_count / 2.0) * 100.0)
    profiles_component = min(100.0, (len(coding_profiles) / 2.0) * 100.0)
    portfolio_score = _clamp(
        0.45 * projects_component
        + 0.25 * links_score
        + 0.15 * certs_component
        + 0.15 * profiles_component
    )
    portfolio_pillar = ReadinessPillarItem(
        key="portfolio",
        name="Project Portfolio",
        weight_percent=10,
        score=portfolio_score,
        weighted_contribution=round(portfolio_score * 0.10, 1),
        status=_pillar_status(portfolio_score),
        summary=(
            f"{ctx.projects_count} project(s) · {dev_milestones_done} dev milestone(s) · "
            f"{certifications_count} certification(s) · {len(coding_profiles)} coding profile(s)."
        ),
        formula="45% Showcase Projects & Completed Dev Milestones (3=100%) + 25% GitHub & LinkedIn + 15% Certifications + 15% Coding Profiles.",
        metrics=[
            PillarMetricItem(label="Projects", value=f"{ctx.projects_count}/3"),
            PillarMetricItem(label="Dev Milestones", value=str(dev_milestones_done)),
            PillarMetricItem(label="Certifications", value=str(certifications_count)),
            PillarMetricItem(label="Coding Profiles", value=str(len(coding_profiles))),
        ],
        target_page="Resume & Portfolio",
        action_label="Update Portfolio",
    )

    # --------------------------------------------------
    # 7. Application Activity (5% — supports all Phase 6 statuses)
    # --------------------------------------------------
    apps_total = len(ctx.applications)
    progressed = sum(
        1
        for a in ctx.applications
        if a.status
        in (
            "Assessment",
            "Assessment scheduled",
            "Assessment completed",
            "Interview",
            "Interview scheduled",
            "Interview completed",
            "Selected",
            "Offer received",
        )
    )
    apps_volume = min(100.0, (apps_total / 5.0) * 100.0)
    pipeline_score = min(100.0, (progressed / 2.0) * 100.0)
    discovery_score = min(100.0, (saved_opportunities_count / 3.0) * 100.0)
    applications_score = _clamp(
        0.45 * apps_volume + 0.30 * pipeline_score + 0.25 * discovery_score
    )
    applications_pillar = ReadinessPillarItem(
        key="applications",
        name="Application Activity",
        weight_percent=5,
        score=applications_score,
        weighted_contribution=round(applications_score * 0.05, 1),
        status=_pillar_status(applications_score),
        summary=(
            f"{apps_total} tracked application(s) · {progressed} reached Assessment/Interview/Offer · "
            f"{saved_opportunities_count} saved opportunity(ies)."
        ),
        formula="45% Tracked Applications (5=100%) + 30% Pipeline Progression + 25% Saved Opportunities (3=100%).",
        metrics=[
            PillarMetricItem(label="Applications", value=str(apps_total)),
            PillarMetricItem(label="Active Pipeline", value=str(ctx.snapshot.applications_active)),
            PillarMetricItem(label="Progressed", value=str(progressed)),
            PillarMetricItem(label="Saved Jobs", value=str(saved_opportunities_count)),
        ],
        target_page="Job Discovery",
        action_label="Explore Opportunities",
    )

    # Avoid penalizing students simply because optional tracks are disabled:
    # if 'dsa' is disabled and student has no DSA activity, or 'development' is disabled,
    # exclude optional disabled pillars from the weighted denominator & re-normalize active weights to 100%.
    raw_pillars = [
        dsa_pillar,
        skills_pillar,
        consistency_pillar,
        interview_pillar,
        resume_pillar,
        portfolio_pillar,
        applications_pillar,
    ]
    disabled_optional_keys: set[str] = set()
    if "dsa" not in enabled_tracks and effective_solved == 0:
        disabled_optional_keys.update({"dsa", "consistency"})
    if "development" not in enabled_tracks and effective_projects == 0:
        disabled_optional_keys.add("portfolio")

    active_weight_sum = sum(
        p.weight_percent for p in raw_pillars if p.key not in disabled_optional_keys
    ) or 100
    pillars: list[ReadinessPillarItem] = []
    for p in raw_pillars:
        if p.key in disabled_optional_keys:
            p.weight_percent = 0
            p.weighted_contribution = 0.0
            p.status = "Optional (Track Disabled)"
        elif disabled_optional_keys:
            scaled_wt = round((p.weight_percent / active_weight_sum) * 100)
            p.weight_percent = scaled_wt
            p.weighted_contribution = round(p.score * (scaled_wt / 100.0), 1)
        pillars.append(p)

    overall_score = _clamp(
        sum(
            p.score * (p.weight_percent / max(1, sum(x.weight_percent for x in pillars)))
            for p in pillars
        )
    )
    band = _readiness_band(overall_score)
    pillar_map = {p.key: p.score for p in pillars}

    if persist_snapshot and role_override is None:
        _upsert_daily_snapshot(
            db=db,
            user_id=user.id,
            target_role=target_role,
            overall_score=overall_score,
            band=band,
            pillar_scores=pillar_map,
        )
        db.commit()

    # Load historical snapshots (oldest -> newest for chart)
    raw_history = list(
        db.scalars(
            select(ReadinessSnapshot)
            .where(ReadinessSnapshot.user_id == user.id)
            .order_by(ReadinessSnapshot.snapshot_date.desc())
            .limit(30)
        ).all()
    )
    raw_history.reverse()

    history = [
        ReadinessHistoryPoint(
            snapshot_date=snap.snapshot_date,
            label=snap.snapshot_date.strftime("%b %d"),
            overall_score=snap.overall_score,
            readiness_band=snap.readiness_band,
            target_role=snap.target_role,
            pillar_scores={k: int(v) for k, v in (snap.pillar_scores or {}).items()},
        )
        for snap in raw_history
    ]

    score_delta: int | None = None
    if len(history) >= 2:
        score_delta = overall_score - history[-2].overall_score

    strengths = [p.name for p in sorted(pillars, key=lambda item: -item.score) if p.score >= 70][:3]
    focus_areas = [p.name for p in sorted(pillars, key=lambda item: item.score) if p.score < 65][:3]

    # Actionable next-best-step recommendations ordered by weighted upside
    recommendations: list[ReadinessRecommendationItem] = []

    if not has_resume or latest_resume is None:
        recommendations.append(
            ReadinessRecommendationItem(
                priority="High",
                pillar="Resume Readiness",
                title="Upload and analyze your PDF resume",
                reason="Resume Readiness carries 15% of your score and also powers skill matching in Job Discovery.",
                estimated_impact="+8 to +14 pts",
                action_label="Open Resume Analyzer",
                target_page="Resume Analyzer",
            )
        )
    elif latest_resume.overall_score < 75:
        recommendations.append(
            ReadinessRecommendationItem(
                priority="Medium",
                pillar="Resume Readiness",
                title=f"Raise your Resume Analyzer score above 75 (currently {latest_resume.overall_score}/100)",
                reason=f"Addressing {len(latest_resume.missing_skills or [])} missing role skill(s) and quantified project bullet points lifts resume readiness directly.",
                estimated_impact="+3 to +6 pts",
                action_label="Improve Resume",
                target_page="Resume Analyzer",
            )
        )

    if dsa_score < 70:
        weak_hint = (
            f"Prioritize weak topics ({', '.join(w.topic for w in dsa.weak_topics[:2])})"
            if dsa.weak_topics
            else f"Expand into uncovered core topics ({', '.join(dsa.uncovered_core_topics[:2])})"
            if dsa.uncovered_core_topics
            else "Build steady Medium-difficulty problem volume."
        )
        recommendations.append(
            ReadinessRecommendationItem(
                priority="High",
                pillar="DSA Preparation",
                title="Close DSA coverage and volume gaps",
                reason=f"DSA carries the highest weight (25%). {weak_hint}.",
                estimated_impact="+6 to +12 pts",
                action_label="Open DSA Analytics",
                target_page="DSA Analytics",
            )
        )

    if interviews.completed_sessions < 2 or (interviews.overall_average_score or 0) < 75:
        recommendations.append(
            ReadinessRecommendationItem(
                priority="High" if interviews.completed_sessions == 0 else "Medium",
                pillar="Interview Preparation",
                title=(
                    "Complete your first AI Mock Interview"
                    if interviews.completed_sessions == 0
                    else f"Complete a second AI Mock Interview to reach full confidence ({interviews.completed_sessions}/2)"
                ),
                reason=(
                    f"Focus on {interviews.weakest_category} and core CS fundamentals (Java, DBMS, OS, CN, OOP)."
                    if interviews.weakest_category
                    else "Practicing rubric-scored technical and behavioral rounds builds full Interview Preparation credit (15% weight)."
                ),
                estimated_impact="+5 to +10 pts",
                action_label="Start Mock Interview",
                target_page="Mock Interviews",
            )
        )

    if skill_gaps.missing_count > 0:
        missing_names = [s.skill_name for s in skill_gaps.skills if s.status == "Missing"][:3]
        recommendations.append(
            ReadinessRecommendationItem(
                priority="High" if skills_score < 50 else "Medium",
                pillar="Technical Skills",
                title=f"Track and build missing {target_role} skills",
                reason=f"Missing benchmark skills: {', '.join(missing_names)}.",
                estimated_impact="+4 to +8 pts",
                action_label="Review Skill Gaps",
                target_page="AI Assistant",
            )
        )

    if consistency_score < 65:
        recommendations.append(
            ReadinessRecommendationItem(
                priority="Medium",
                pillar="Coding Consistency",
                title="Maintain a 5+ day active coding streak",
                reason=f"You have {dsa.consistency.active_days_last_30}/30 active days and {dsa.due_revisions_count} due revision(s). Daily 30-minute practice compounds consistency.",
                estimated_impact="+4 to +7 pts",
                action_label="Log Practice",
                target_page="DSA Tracker",
            )
        )

    if portfolio_score < 70:
        recommendations.append(
            ReadinessRecommendationItem(
                priority="Medium" if ctx.projects_count < 2 else "Low",
                pillar="Project Portfolio",
                title="Strengthen portfolio proof-of-work & coding profiles",
                reason=f"Add up to 3 well-documented projects ({ctx.projects_count}/3), GitHub/LinkedIn links, and connected LeetCode/coding profiles.",
                estimated_impact="+3 to +6 pts",
                action_label="Update Portfolio",
                target_page="Resume & Portfolio",
            )
        )

    if applications_score < 60:
        recommendations.append(
            ReadinessRecommendationItem(
                priority="Low",
                pillar="Application Activity",
                title="Discover and track target internships or fresher roles",
                reason=f"You currently have {apps_total} tracked application(s) and {saved_opportunities_count} saved opportunity(ies).",
                estimated_impact="+2 to +4 pts",
                action_label="Explore Job Discovery",
                target_page="Job Discovery",
            )
        )

    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    recommendations.sort(key=lambda r: priority_rank.get(r.priority, 9))

    return PlacementReadinessResponse(
        target_role=target_role,
        available_roles=list(ROLE_SKILL_BENCHMARKS.keys()),
        overall_score=overall_score,
        readiness_band=band,
        score_delta=score_delta,
        pillars=pillars,
        strengths=strengths,
        focus_areas=focus_areas,
        recommendations=recommendations[:6],
        history=history,
        formula_summary=FORMULA_SUMMARY,
        disclaimer=READINESS_DISCLAIMER,
        computed_at=datetime.now(timezone.utc),
    )
