from __future__ import annotations

from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.interview_progress import InterviewProgress
from app.models.portfolio import Portfolio, Project
from app.models.roadmap_task import RoadmapTask
from app.models.skill import Skill
from app.models.user import User
from app.schemas.ai_assistant import (
    AssistantOverviewResponse,
    DailyPlanBlock,
    DailyPlanResponse,
    DynamicRoadmapResponse,
    IntelligentDSARecommendation,
    IntelligentDSARecommendationsResponse,
    PreparationSnapshot,
    PriorityActionItem,
    RoadmapMilestoneProposal,
    SkillGapAnalysisResponse,
    SkillGapItem,
    SkillResourceItem,
)
from app.schemas.dsa_analytics import DSAAnalyticsOverview
from app.services.ai_provider_service import get_provider_status
from app.services.dsa_analytics_service import build_dsa_analytics


@dataclass(frozen=True)
class RoleSkillSpec:
    skill_name: str
    importance: str  # "Core" | "Recommended"
    target_proficiency: int
    aliases: tuple[str, ...]
    practice_task: str
    resources: tuple[tuple[str, str, str], ...]  # (title, url, source_type)


# Official, real documentation & free references (no fabricated links or courses).
SKILL_CATALOG: dict[str, RoleSkillSpec] = {
    "Data Structures & Algorithms": RoleSkillSpec(
        skill_name="Data Structures & Algorithms",
        importance="Core",
        target_proficiency=80,
        aliases=("dsa", "algorithms", "data structures"),
        practice_task="Solve 2 Medium problems across your weakest DSA topic and document time/space complexity.",
        resources=(
            ("CP-Algorithms Reference", "https://cp-algorithms.com/", "Free Reference"),
            ("Visualgo Data Structure Visualizations", "https://visualgo.net/en", "Interactive Visualizer"),
        ),
    ),
    "Java": RoleSkillSpec(
        skill_name="Java",
        importance="Core",
        target_proficiency=75,
        aliases=("core java", "java 17", "java 21"),
        practice_task="Implement a thread-safe LRU cache using Collections, Generics, and unit tests.",
        resources=(
            ("Oracle Dev.java Learning Hub", "https://dev.java/learn/", "Official Docs"),
        ),
    ),
    "Python": RoleSkillSpec(
        skill_name="Python",
        importance="Core",
        target_proficiency=75,
        aliases=("python 3", "py"),
        practice_task="Build a CLI or FastAPI microservice using type hints, dataclasses, and unittest.",
        resources=(
            ("Official Python Documentation", "https://docs.python.org/3/tutorial/", "Official Docs"),
        ),
    ),
    "SQL & PostgreSQL": RoleSkillSpec(
        skill_name="SQL & PostgreSQL",
        importance="Core",
        target_proficiency=75,
        aliases=("sql", "postgresql", "postgres", "mysql", "dbms", "databases"),
        practice_task="Design a normalized 3NF schema, write JOIN/window-function queries, and inspect EXPLAIN ANALYZE.",
        resources=(
            ("PostgreSQL Official Documentation", "https://www.postgresql.org/docs/current/tutorial.html", "Official Docs"),
        ),
    ),
    "Git & GitHub": RoleSkillSpec(
        skill_name="Git & GitHub",
        importance="Core",
        target_proficiency=75,
        aliases=("git", "github", "version control"),
        practice_task="Practice branching, interactive rebase, resolving merge conflicts, and writing clean PR descriptions.",
        resources=(
            ("Pro Git Book (Official Free Book)", "https://git-scm.com/book/en/v2", "Official Docs"),
        ),
    ),
    "JavaScript": RoleSkillSpec(
        skill_name="JavaScript",
        importance="Core",
        target_proficiency=75,
        aliases=("js", "es6", "ecmascript"),
        practice_task="Implement debounce, throttle, and Promise.all from scratch and explain the event loop.",
        resources=(
            ("MDN JavaScript Guide", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide", "Official Docs"),
        ),
    ),
    "TypeScript": RoleSkillSpec(
        skill_name="TypeScript",
        importance="Recommended",
        target_proficiency=70,
        aliases=("ts",),
        practice_task="Add strict types and discriminated unions to a frontend API client.",
        resources=(
            ("TypeScript Official Handbook", "https://www.typescriptlang.org/docs/handbook/intro.html", "Official Docs"),
        ),
    ),
    "React": RoleSkillSpec(
        skill_name="React",
        importance="Core",
        target_proficiency=75,
        aliases=("reactjs", "react.js"),
        practice_task="Build a data-fetching dashboard view with custom hooks, error states, and accessible modals.",
        resources=(
            ("Official React Documentation", "https://react.dev/learn", "Official Docs"),
        ),
    ),
    "HTML & CSS": RoleSkillSpec(
        skill_name="HTML & CSS",
        importance="Core",
        target_proficiency=75,
        aliases=("html", "css", "html5", "css3", "tailwind"),
        practice_task="Build a responsive semantic layout using CSS Grid, Flexbox, and keyboard focus states.",
        resources=(
            ("MDN HTML & CSS Learning Area", "https://developer.mozilla.org/en-US/docs/Learn_web_development", "Official Docs"),
        ),
    ),
    "REST APIs & Backend": RoleSkillSpec(
        skill_name="REST APIs & Backend",
        importance="Core",
        target_proficiency=75,
        aliases=("fastapi", "node.js", "nodejs", "express", "spring boot", "django", "rest", "api", "backend"),
        practice_task="Build an authenticated CRUD API with input validation, pagination, and integration tests.",
        resources=(
            ("FastAPI Official Tutorial", "https://fastapi.tiangolo.com/tutorial/", "Official Docs"),
            ("MDN HTTP Overview", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview", "Official Docs"),
        ),
    ),
    "Object-Oriented Programming": RoleSkillSpec(
        skill_name="Object-Oriented Programming",
        importance="Core",
        target_proficiency=75,
        aliases=("oop", "oops", "object oriented programming", "solid"),
        practice_task="Design a Parking Lot or Library system applying SOLID principles and composition.",
        resources=(
            ("Refactoring Guru — Design Patterns", "https://refactoring.guru/design-patterns", "Free Reference"),
        ),
    ),
    "OS & Computer Networks": RoleSkillSpec(
        skill_name="OS & Computer Networks",
        importance="Recommended",
        target_proficiency=70,
        aliases=("os", "operating systems", "computer networks", "cn", "networking", "linux"),
        practice_task="Summarize process/thread scheduling, deadlocks, TCP 3-way handshake, and HTTP/TLS lifecycle.",
        resources=(
            ("OSTEP — Operating Systems: Three Easy Pieces", "https://pages.cs.wisc.edu/~remzi/OSTEP/", "Free Textbook"),
        ),
    ),
    "Docker & Linux": RoleSkillSpec(
        skill_name="Docker & Linux",
        importance="Recommended",
        target_proficiency=65,
        aliases=("docker", "containers", "linux", "bash", "ci/cd"),
        practice_task="Write a multi-stage Dockerfile and docker-compose setup for a web backend + PostgreSQL.",
        resources=(
            ("Docker Official Getting Started", "https://docs.docker.com/get-started/", "Official Docs"),
        ),
    ),
    "System Design Basics": RoleSkillSpec(
        skill_name="System Design Basics",
        importance="Recommended",
        target_proficiency=65,
        aliases=("system design", "lld", "hld", "scalability"),
        practice_task="Sketch architecture for a URL shortener covering database indexing, caching, and rate limiting.",
        resources=(
            ("System Design Primer (GitHub)", "https://github.com/donnemartin/system-design-primer", "Open Source Guide"),
        ),
    ),
    "Data Analysis & Pandas": RoleSkillSpec(
        skill_name="Data Analysis & Pandas",
        importance="Core",
        target_proficiency=75,
        aliases=("pandas", "numpy", "data analysis", "excel", "power bi", "tableau"),
        practice_task="Clean a public CSV dataset, compute cohort aggregations, and document key insights.",
        resources=(
            ("Pandas Official User Guide", "https://pandas.pydata.org/docs/user_guide/index.html", "Official Docs"),
        ),
    ),
    "Machine Learning & LLMs": RoleSkillSpec(
        skill_name="Machine Learning & LLMs",
        importance="Core",
        target_proficiency=75,
        aliases=("machine learning", "ml", "deep learning", "llm", "ai", "pytorch", "scikit-learn"),
        practice_task="Train and evaluate a baseline classifier with cross-validation and precision/recall metrics.",
        resources=(
            ("scikit-learn Official User Guide", "https://scikit-learn.org/stable/user_guide.html", "Official Docs"),
        ),
    ),
    "Cloud Fundamentals": RoleSkillSpec(
        skill_name="Cloud Fundamentals",
        importance="Core",
        target_proficiency=70,
        aliases=("aws", "gcp", "azure", "cloud", "terraform", "kubernetes"),
        practice_task="Deploy a containerized service with environment variables, health checks, and least-privilege IAM.",
        resources=(
            ("Google Cloud Architecture Framework", "https://cloud.google.com/architecture/framework", "Official Docs"),
        ),
    ),
}

ROLE_SKILL_BENCHMARKS: dict[str, tuple[str, ...]] = {
    "Software Developer": (
        "Data Structures & Algorithms",
        "Object-Oriented Programming",
        "SQL & PostgreSQL",
        "REST APIs & Backend",
        "Git & GitHub",
        "OS & Computer Networks",
        "System Design Basics",
    ),
    "Software Engineer": (
        "Data Structures & Algorithms",
        "Object-Oriented Programming",
        "SQL & PostgreSQL",
        "REST APIs & Backend",
        "Git & GitHub",
        "OS & Computer Networks",
        "System Design Basics",
    ),
    "Full Stack Developer": (
        "JavaScript",
        "React",
        "HTML & CSS",
        "REST APIs & Backend",
        "SQL & PostgreSQL",
        "Data Structures & Algorithms",
        "Git & GitHub",
        "TypeScript",
    ),
    "Backend Developer": (
        "REST APIs & Backend",
        "SQL & PostgreSQL",
        "Data Structures & Algorithms",
        "Object-Oriented Programming",
        "OS & Computer Networks",
        "Docker & Linux",
        "System Design Basics",
        "Git & GitHub",
    ),
    "Frontend Developer": (
        "JavaScript",
        "React",
        "HTML & CSS",
        "TypeScript",
        "Git & GitHub",
        "Data Structures & Algorithms",
    ),
    "Data Analyst": (
        "SQL & PostgreSQL",
        "Python",
        "Data Analysis & Pandas",
        "Git & GitHub",
    ),
    "AI Engineer": (
        "Python",
        "Machine Learning & LLMs",
        "Data Structures & Algorithms",
        "REST APIs & Backend",
        "SQL & PostgreSQL",
        "Docker & Linux",
        "Git & GitHub",
    ),
    "Data Engineer": (
        "Python",
        "SQL & PostgreSQL",
        "Data Analysis & Pandas",
        "Docker & Linux",
        "Cloud Fundamentals",
        "Git & GitHub",
    ),
    "Cloud Engineer": (
        "Cloud Fundamentals",
        "Docker & Linux",
        "OS & Computer Networks",
        "Python",
        "Git & GitHub",
    ),
    "DevOps Engineer": (
        "Docker & Linux",
        "Cloud Fundamentals",
        "OS & Computer Networks",
        "Python",
        "Git & GitHub",
    ),
}


def resolve_role_key(raw_role: str | None) -> str:
    if not raw_role or not raw_role.strip():
        return "Software Developer"
    cleaned = raw_role.strip()
    for role in ROLE_SKILL_BENCHMARKS:
        if role.lower() == cleaned.lower():
            return role
    lower = cleaned.lower()
    if "full" in lower:
        return "Full Stack Developer"
    if "front" in lower:
        return "Frontend Developer"
    if "back" in lower:
        return "Backend Developer"
    if "ai" in lower or "ml" in lower:
        return "AI Engineer"
    if "analyst" in lower:
        return "Data Analyst"
    if "data" in lower:
        return "Data Engineer"
    if "devops" in lower:
        return "DevOps Engineer"
    if "cloud" in lower:
        return "Cloud Engineer"
    return "Software Developer"


@dataclass
class StudentContext:
    user: User
    target_role: str
    dsa: DSAAnalyticsOverview
    skills: list[Skill]
    roadmap_tasks: list[RoadmapTask]
    applications: list[Application]
    interview_count: int
    projects_count: int
    has_resume: bool
    snapshot: PreparationSnapshot


def build_student_context(db: Session, user: User) -> StudentContext:
    dsa = build_dsa_analytics(db=db, user_id=user.id)

    skills = list(
        db.scalars(select(Skill).where(Skill.user_id == user.id)).all()
    )
    roadmap_tasks = list(
        db.scalars(
            select(RoadmapTask)
            .where(RoadmapTask.user_id == user.id)
            .order_by(RoadmapTask.week_number.asc(), RoadmapTask.id.asc())
        ).all()
    )
    applications = list(
        db.scalars(select(Application).where(Application.user_id == user.id)).all()
    )
    interview_progress = list(
        db.scalars(
            select(InterviewProgress).where(InterviewProgress.user_id == user.id)
        ).all()
    )
    portfolio = db.scalar(
        select(Portfolio).where(Portfolio.user_id == user.id)
    )
    projects = list(
        db.scalars(select(Project).where(Project.user_id == user.id)).all()
    )

    skills_total = len(skills)
    skills_completed = sum(1 for s in skills if s.status == "Completed")
    avg_proficiency = (
        round(sum(s.proficiency for s in skills) / skills_total)
        if skills_total > 0
        else 0
    )
    roadmap_completed = sum(1 for t in roadmap_tasks if t.completed)
    active_apps = sum(
        1
        for a in applications
        if a.status in ("Applied", "Assessment", "Interview")
    )
    target_role = (user.target_role or "").strip() or "Software Developer"

    snapshot = PreparationSnapshot(
        target_role=target_role,
        dsa_solved=dsa.solved_count,
        dsa_tracked=dsa.total_tracked,
        dsa_completion_rate=dsa.completion_rate,
        consistency_score=dsa.consistency.consistency_score,
        current_streak_days=dsa.consistency.current_streak_days,
        due_revisions=dsa.due_revisions_count,
        weak_topics=[w.topic for w in dsa.weak_topics],
        skills_total=skills_total,
        skills_completed=skills_completed,
        avg_skill_proficiency=avg_proficiency,
        roadmap_completed=roadmap_completed,
        roadmap_total=len(roadmap_tasks),
        applications_total=len(applications),
        applications_active=active_apps,
        interview_questions_completed=len(interview_progress),
        projects_count=len(projects),
        has_resume=bool(portfolio and portfolio.resume_name),
        external_coding_solved=dsa.external_profiles_solved,
    )

    return StudentContext(
        user=user,
        target_role=target_role,
        dsa=dsa,
        skills=skills,
        roadmap_tasks=roadmap_tasks,
        applications=applications,
        interview_count=len(interview_progress),
        projects_count=len(projects),
        has_resume=bool(portfolio and portfolio.resume_name),
        snapshot=snapshot,
    )


def _match_student_skill(spec: RoleSkillSpec, student_skills: list[Skill]) -> Skill | None:
    targets = {spec.skill_name.lower(), *(a.lower() for a in spec.aliases)}
    for skill in student_skills:
        s_name = skill.skill_name.strip().lower()
        if s_name in targets:
            return skill
        for alias in targets:
            if len(alias) >= 3 and (alias in s_name or s_name in alias):
                return skill
    return None


def analyze_skill_gaps(
    ctx: StudentContext,
    role_override: str | None = None,
) -> SkillGapAnalysisResponse:
    role_key = resolve_role_key(role_override or ctx.target_role)
    required_names = ROLE_SKILL_BENCHMARKS[role_key]

    items: list[SkillGapItem] = []
    strong_count = 0
    needs_improvement_count = 0
    missing_count = 0

    for name in required_names:
        spec = SKILL_CATALOG[name]
        matched = _match_student_skill(spec, ctx.skills)

        if matched is None:
            # Also treat active DSA solving as partial signal for DSA competency only if explicitly tracked
            status_label = "Missing"
            current_prof = None
            missing_count += 1
        elif matched.status == "Completed" or matched.proficiency >= spec.target_proficiency:
            status_label = "Strong"
            current_prof = matched.proficiency
            strong_count += 1
        else:
            status_label = "Needs Improvement"
            current_prof = matched.proficiency
            needs_improvement_count += 1

        items.append(
            SkillGapItem(
                skill_name=spec.skill_name,
                importance=spec.importance,
                status=status_label,
                current_proficiency=current_prof,
                target_proficiency=spec.target_proficiency,
                practice_task=spec.practice_task,
                resources=[
                    SkillResourceItem(title=t, url=u, source_type=st)
                    for t, u, st in spec.resources
                ],
            )
        )

    # Coverage weights Strong as 1.0 and Needs Improvement as 0.5
    total_required = len(required_names)
    weighted_score = strong_count + 0.5 * needs_improvement_count
    coverage_percent = (
        round((weighted_score / total_required) * 100) if total_required > 0 else 0
    )

    # Sort Missing -> Needs Improvement -> Strong
    order_map = {"Missing": 0, "Needs Improvement": 1, "Strong": 2}
    items.sort(key=lambda item: (order_map[item.status], 0 if item.importance == "Core" else 1, item.skill_name))

    return SkillGapAnalysisResponse(
        target_role=role_key,
        available_roles=list(ROLE_SKILL_BENCHMARKS.keys()),
        coverage_percent=coverage_percent,
        strong_count=strong_count,
        needs_improvement_count=needs_improvement_count,
        missing_count=missing_count,
        benchmark_note=(
            f"Based on general campus placement preparation benchmarks for {role_key} roles "
            "compared against your Skills Tracker. Individual employers may require specific frameworks."
        ),
        skills=items,
    )


def generate_daily_study_plan(
    ctx: StudentContext,
    available_minutes: int = 120,
    focus: str = "balanced",
) -> DailyPlanResponse:
    gap_report = analyze_skill_gaps(ctx)
    missing_or_weak_skills = [
        s for s in gap_report.skills if s.status in ("Missing", "Needs Improvement")
    ]
    due_revs = [
        r for r in ctx.dsa.revision_queue if r.urgency in ("Overdue", "Due today")
    ]
    weak_topics = ctx.dsa.weak_topics
    uncovered = ctx.dsa.uncovered_core_topics

    blocks: list[DailyPlanBlock] = []
    remaining = available_minutes

    def add_block(
        category: str,
        title: str,
        minutes: int,
        priority: str,
        reason: str,
        steps: list[str],
    ) -> None:
        nonlocal remaining
        allocated = min(remaining, max(15, minutes))
        if allocated <= 0:
            return
        blocks.append(
            DailyPlanBlock(
                order=len(blocks) + 1,
                category=category,
                title=title,
                duration_minutes=allocated,
                priority=priority,
                reason=reason,
                actionable_steps=steps,
            )
        )
        remaining -= allocated

    # Block 1: Spaced repetition revisions (highest priority if any due or revision focus)
    if due_revs or focus == "revision":
        rev_time = round(available_minutes * (0.50 if focus == "revision" else 0.25))
        if due_revs:
            top_rev_titles = [r.title for r in due_revs[:3]]
            add_block(
                category="Revision",
                title=f"Spaced-repetition recall: {top_rev_titles[0]}"
                + (f" (+{len(top_rev_titles) - 1} more)" if len(top_rev_titles) > 1 else ""),
                minutes=rev_time,
                priority="High",
                reason=f"You have {len(due_revs)} problem(s) due for recall review today.",
                steps=[
                    f"Re-solve without peeking: {', '.join(top_rev_titles)}.",
                    "Write time & space complexity and log your 1–5 confidence in DSA Analytics.",
                ],
            )
        else:
            add_block(
                category="Revision",
                title="Consolidate solved DSA patterns",
                minutes=rev_time,
                priority="Medium",
                reason="Revision focus selected; reviewing past approaches strengthens interview recall.",
                steps=[
                    "Pick 2 previously solved Medium problems and explain the invariant out loud.",
                    "Flag any shaky problem as Revision in DSA Tracker.",
                ],
            )

    # Block 2: Weak-topic DSA practice
    if remaining >= 20:
        dsa_ratio = 0.65 if focus == "dsa" else 0.25 if focus in ("skills", "interviews") else 0.40
        dsa_time = round(available_minutes * dsa_ratio)
        if weak_topics:
            primary_weak = weak_topics[0]
            add_block(
                category="DSA",
                title=f"Strengthen weak topic: {primary_weak.topic}",
                minutes=dsa_time,
                priority="High",
                reason=f"{primary_weak.topic} mastery is {primary_weak.mastery_score}% ({primary_weak.solved}/{primary_weak.total} solved).",
                steps=[
                    primary_weak.recommended_action,
                    "Timebox 25 minutes per problem before reviewing hints, then add notes in DSA Tracker.",
                ],
            )
        elif uncovered:
            add_block(
                category="DSA",
                title=f"Start core interview topic: {uncovered[0]}",
                minutes=dsa_time,
                priority="High",
                reason=f"{uncovered[0]} is an uncovered core placement topic with 0 tracked problems.",
                steps=[
                    f"Learn the core pattern for {uncovered[0]} and solve 1 Easy + 1 Medium problem.",
                    "Track both in DSA Tracker to kick off spaced repetition.",
                ],
            )
        else:
            add_block(
                category="DSA",
                title="Timed Medium/Hard DSA drill",
                minutes=dsa_time,
                priority="Medium",
                reason=f"Daily target is {ctx.dsa.targets.daily_target} problem(s); maintain your {ctx.dsa.consistency.current_streak_days}d streak.",
                steps=[
                    "Solve 1–2 Medium/Hard problems under a 40-minute interview timer.",
                    "Record edge cases and alternative approaches in notes.",
                ],
            )

    # Block 3: Skill gap closure
    if remaining >= 20 and focus != "dsa":
        skill_ratio = 0.55 if focus == "skills" else 0.25
        skill_time = round(available_minutes * skill_ratio)
        if missing_or_weak_skills:
            top_skill = missing_or_weak_skills[0]
            add_block(
                category="Skills",
                title=f"Skill gap sprint: {top_skill.skill_name}",
                minutes=skill_time,
                priority="High" if top_skill.importance == "Core" else "Medium",
                reason=f"{top_skill.skill_name} is {top_skill.status} for {gap_report.target_role}.",
                steps=[
                    top_skill.practice_task,
                    "Update your proficiency in Skills Tracker once you finish the hands-on exercise.",
                ],
            )

    # Block 4: Interview prep / Portfolio / Remaining time
    if remaining >= 15:
        if not ctx.has_resume and focus == "balanced":
            add_block(
                category="Portfolio",
                title="Upload and review your placement resume",
                minutes=remaining,
                priority="Medium",
                reason="No PDF resume is currently uploaded in Resume & Portfolio.",
                steps=[
                    "Export an updated 1-page PDF resume highlighting your strongest projects and tech stack.",
                    "Upload it in Resume & Portfolio and verify GitHub/LinkedIn links.",
                ],
            )
        else:
            add_block(
                category="Interviews",
                title=f"Mock interview Q&A ({ctx.target_role})",
                minutes=remaining,
                priority="Medium" if focus != "interviews" else "High",
                reason=f"You have completed {ctx.interview_count} mock interview question(s) so far.",
                steps=[
                    "Practice 3–4 questions in Mock Interviews (DSA, DBMS, OS, OOP, or HR) without revealing answers first.",
                    "Speak each answer aloud in under 2 minutes using clear structure.",
                ],
            )

    total_allocated = sum(b.duration_minutes for b in blocks)
    summary = (
        f"Built a {total_allocated}-minute {focus} study schedule for {ctx.target_role} "
        f"using your {len(due_revs)} due revision(s), {len(weak_topics)} weak DSA topic(s), "
        f"and {gap_report.missing_count} missing role skill(s)."
    )

    return DailyPlanResponse(
        target_role=ctx.target_role,
        focus=focus,
        total_minutes=total_allocated,
        summary=summary,
        blocks=blocks,
    )


def generate_dynamic_roadmap(
    ctx: StudentContext,
    duration_weeks: int = 6,
    hours_per_day: int = 2,
    target_role: str | None = None,
) -> DynamicRoadmapResponse:
    role_key = resolve_role_key(target_role or ctx.target_role)
    gap_report = analyze_skill_gaps(ctx, role_override=role_key)
    existing_titles = {t.title.strip().lower() for t in ctx.roadmap_tasks}

    weak_topics = [w.topic for w in ctx.dsa.weak_topics]
    uncovered_topics = list(ctx.dsa.uncovered_core_topics)
    dsa_queue = weak_topics + [t for t in uncovered_topics if t not in weak_topics]
    if not dsa_queue:
        dsa_queue = ["Dynamic Programming", "Graphs", "Trees", "Binary Search"]

    skill_gaps = [
        s.skill_name for s in gap_report.skills if s.status in ("Missing", "Needs Improvement")
    ]

    weekly_hours = hours_per_day * 6  # 6 active study days + 1 rest/buffer day
    milestones: list[RoadmapMilestoneProposal] = []

    for week in range(1, duration_weeks + 1):
        if week == duration_weeks:
            title = f"Full Mock Interviews, Resume Polish & {role_key} Applications"
            desc = (
                "Complete 2 timed mock interviews (DSA + CS fundamentals + behavioral), "
                "finalize resume bullets around measurable project impact, and submit targeted applications."
            )
            focus_area = "Interviews"
        elif week == duration_weeks - 1 and duration_weeks >= 4:
            title = f"Spaced Repetition Consolidation & {role_key} Portfolio Project"
            desc = (
                "Clear all overdue DSA revisions, write clean README/architecture docs for your flagship project, "
                "and rehearse deep-dive technical Q&A."
            )
            focus_area = "Projects"
        elif week % 2 == 1 or not skill_gaps:
            topic_idx = ((week - 1) // 2) % len(dsa_queue)
            topic = dsa_queue[topic_idx]
            is_weak = topic in weak_topics
            title = (
                f"Fix Weak DSA Topic: {topic}"
                if is_weak
                else f"Master Core DSA Topic: {topic}"
            )
            desc = (
                f"Solve 5–7 structured problems in {topic} (focus on Medium patterns), "
                "log notes in DSA Tracker, and complete all scheduled spaced-repetition reviews."
            )
            focus_area = "DSA"
        else:
            skill_idx = ((week // 2) - 1) % len(skill_gaps)
            skill_name = skill_gaps[skill_idx]
            spec = SKILL_CATALOG.get(skill_name)
            task_hint = spec.practice_task if spec else f"Build a hands-on mini-project applying {skill_name}."
            title = f"Close Role Skill Gap: {skill_name}"
            desc = f"{task_hint} Pair this with {ctx.dsa.targets.daily_target} daily DSA problem(s) to preserve streak."
            focus_area = "Skills"

        milestones.append(
            RoadmapMilestoneProposal(
                week_number=week,
                title=title,
                description=desc,
                focus_area=focus_area,
                estimated_hours=weekly_hours,
                already_in_roadmap=title.strip().lower() in existing_titles,
            )
        )

    adaptation_summary = (
        f"Adapted a {duration_weeks}-week roadmap ({hours_per_day} hrs/day, ~{weekly_hours} hrs/week) "
        f"for {role_key} prioritizing {len(weak_topics)} weak DSA topic(s), "
        f"{len(skill_gaps)} missing/developing role skill(s), and interview readiness."
    )

    return DynamicRoadmapResponse(
        target_role=role_key,
        duration_weeks=duration_weeks,
        hours_per_day=hours_per_day,
        adaptation_summary=adaptation_summary,
        milestones=milestones,
    )


def get_intelligent_dsa_recommendations(
    ctx: StudentContext,
) -> IntelligentDSARecommendationsResponse:
    mastered_topics = {
        t.topic for t in ctx.dsa.topic_analysis if t.strength_band == "Strong"
    }
    weak_topics = [w.topic for w in ctx.dsa.weak_topics]

    filtered: list[IntelligentDSARecommendation] = []
    for rec in ctx.dsa.recommendations:
        # Avoid recommending practice suggestions from already-mastered topics
        if rec.kind == "practice_suggestion" and rec.topic in mastered_topics:
            continue
        filtered.append(
            IntelligentDSARecommendation(
                kind=rec.kind,
                problem_id=rec.problem_id,
                title=rec.title,
                topic=rec.topic,
                difficulty=rec.difficulty,
                problem_link=rec.problem_link,
                priority=rec.priority,
                reason=rec.reason,
            )
        )

    if weak_topics:
        guidance = (
            f"Prioritizing {len(ctx.dsa.revision_queue)} scheduled revision(s) and weak topics "
            f"({', '.join(weak_topics[:3])}) while excluding already mastered topics."
        )
    else:
        guidance = (
            "No weak tracked topics right now — focusing on unfinished problems, due revisions, "
            "and uncovered core placement topics."
        )

    return IntelligentDSARecommendationsResponse(
        weak_topics=weak_topics,
        mastered_topics_excluded=sorted(mastered_topics),
        due_revisions_count=ctx.dsa.due_revisions_count,
        guidance=guidance,
        recommendations=filtered,
    )


def build_assistant_overview(ctx: StudentContext) -> AssistantOverviewResponse:
    provider_status = get_provider_status()
    gap_report = analyze_skill_gaps(ctx)
    snap = ctx.snapshot

    actions: list[PriorityActionItem] = []

    if snap.due_revisions > 0:
        actions.append(
            PriorityActionItem(
                category="Revision",
                priority="High",
                title=f"Complete {snap.due_revisions} due DSA revision(s)",
                detail="Clearing spaced-repetition reviews prevents forgetting patterns you already solved.",
                target_page="DSA Analytics",
            )
        )

    if snap.weak_topics:
        actions.append(
            PriorityActionItem(
                category="DSA",
                priority="High",
                title=f"Strengthen {snap.weak_topics[0]}",
                detail="Flagged as your lowest-mastery tracked topic in DSA Analytics.",
                target_page="DSA Analytics",
            )
        )
    elif snap.dsa_tracked == 0:
        actions.append(
            PriorityActionItem(
                category="DSA",
                priority="High",
                title="Track your first 3 DSA problems",
                detail="Adding solved or attempted problems unlocks topic mastery and spaced repetition.",
                target_page="DSA Tracker",
            )
        )

    missing_core = [s for s in gap_report.skills if s.status == "Missing"]
    if missing_core:
        actions.append(
            PriorityActionItem(
                category="Skills",
                priority="High" if missing_core[0].importance == "Core" else "Medium",
                title=f"Close skill gap: {missing_core[0].skill_name}",
                detail=f"Core competency for {gap_report.target_role} not yet in your Skills Tracker.",
                target_page="Skills",
            )
        )

    if not snap.has_resume:
        actions.append(
            PriorityActionItem(
                category="Portfolio",
                priority="Medium",
                title="Upload your placement resume PDF",
                detail="Keep your resume ready for job applications and upcoming Phase 4 resume analysis.",
                target_page="Resume & Portfolio",
            )
        )

    if snap.interview_questions_completed < 5:
        actions.append(
            PriorityActionItem(
                category="Interviews",
                priority="Normal",
                title="Practice 3 core interview questions",
                detail="Build verbal explanation fluency across DSA, DBMS, OS, OOP, and HR rounds.",
                target_page="Mock Interviews",
            )
        )

    mentor_summary = (
        f"You are preparing for {snap.target_role} with {snap.dsa_solved} solved DSA problem(s) "
        f"(consistency {snap.consistency_score}/100), {gap_report.coverage_percent}% role skill coverage, "
        f"and {snap.roadmap_completed}/{snap.roadmap_total} roadmap milestone(s) completed."
    )

    suggested_prompts = [
        "Analyze my overall placement preparation progress and top 3 priorities.",
        f"Build me a focused study plan for {snap.target_role} today.",
        f"What are my biggest skill gaps for {snap.target_role} and how should I close them?",
        (
            f"How should I improve my weak topic ({snap.weak_topics[0]})?"
            if snap.weak_topics
            else "Which DSA topics and patterns should I prioritize first for placements?"
        ),
        "Explain Dynamic Programming vs. Greedy algorithms for technical interviews.",
        "How should I structure my project explanation and resume bullets?",
    ]

    return AssistantOverviewResponse(
        provider_status=provider_status,
        snapshot=snap,
        mentor_summary=mentor_summary,
        priority_actions=actions[:4],
        suggested_prompts=suggested_prompts,
    )
