from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.coding_profile import CodingProfile
from app.models.dsa_completion import DSACompletion
from app.models.dsa_problem import DSAProblem
from app.models.dsa_target import DSATarget
from app.models.user_settings import UserSettings
from app.schemas.dsa_analytics import (
    CodingConsistencyMetrics,
    DSAAnalyticsOverview,
    DSATargetResponse,
    DailyConsistencyPoint,
    DifficultyPerformanceItem,
    MetricMethodologyItem,
    MonthlyProgressPoint,
    ProblemRecommendationItem,
    RevisionQueueItem,
    TargetProgressItem,
    TopicPerformanceItem,
    WeakTopicItem,
    WeeklyProgressPoint,
)


CORE_PLACEMENT_TOPICS: tuple[str, ...] = (
    "Arrays",
    "Strings",
    "Hashing",
    "Two Pointers",
    "Sliding Window",
    "Binary Search",
    "Linked List",
    "Stacks & Queues",
    "Trees",
    "Graphs",
    "Dynamic Programming",
)

SPACED_REPETITION_INTERVALS_DAYS: tuple[int, ...] = (1, 3, 7, 14, 30, 60)

INITIAL_REVISION_DAYS_BY_DIFFICULTY: dict[str, int] = {
    "Easy": 7,
    "Medium": 3,
    "Hard": 2,
}

# Classic foundational interview problems mapped by topic and difficulty.
# Explicitly surfaced as practice suggestions (never counted as solved stats).
PRACTICE_CATALOG: dict[str, list[dict[str, str]]] = {
    "Arrays": [
        {
            "title": "Two Sum",
            "difficulty": "Easy",
            "link": "https://leetcode.com/problems/two-sum/",
        },
        {
            "title": "Product of Array Except Self",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/product-of-array-except-self/",
        },
        {
            "title": "Merge Intervals",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/merge-intervals/",
        },
    ],
    "Strings": [
        {
            "title": "Valid Anagram",
            "difficulty": "Easy",
            "link": "https://leetcode.com/problems/valid-anagram/",
        },
        {
            "title": "Group Anagrams",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/group-anagrams/",
        },
        {
            "title": "Minimum Window Substring",
            "difficulty": "Hard",
            "link": "https://leetcode.com/problems/minimum-window-substring/",
        },
    ],
    "Hashing": [
        {
            "title": "Longest Consecutive Sequence",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/longest-consecutive-sequence/",
        },
        {
            "title": "Subarray Sum Equals K",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/subarray-sum-equals-k/",
        },
    ],
    "Two Pointers": [
        {
            "title": "Container With Most Water",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/container-with-most-water/",
        },
        {
            "title": "3Sum",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/3sum/",
        },
        {
            "title": "Trapping Rain Water",
            "difficulty": "Hard",
            "link": "https://leetcode.com/problems/trapping-rain-water/",
        },
    ],
    "Sliding Window": [
        {
            "title": "Best Time to Buy and Sell Stock",
            "difficulty": "Easy",
            "link": "https://leetcode.com/problems/best-time-to-buy-and-sell-stock/",
        },
        {
            "title": "Longest Substring Without Repeating Characters",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/longest-substring-without-repeating-characters/",
        },
        {
            "title": "Longest Repeating Character Replacement",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/longest-repeating-character-replacement/",
        },
    ],
    "Binary Search": [
        {
            "title": "Search in Rotated Sorted Array",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/search-in-rotated-sorted-array/",
        },
        {
            "title": "Koko Eating Bananas",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/koko-eating-bananas/",
        },
        {
            "title": "Median of Two Sorted Arrays",
            "difficulty": "Hard",
            "link": "https://leetcode.com/problems/median-of-two-sorted-arrays/",
        },
    ],
    "Linked List": [
        {
            "title": "Reverse Linked List",
            "difficulty": "Easy",
            "link": "https://leetcode.com/problems/reverse-linked-list/",
        },
        {
            "title": "Reorder List",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/reorder-list/",
        },
        {
            "title": "LRU Cache",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/lru-cache/",
        },
    ],
    "Stacks & Queues": [
        {
            "title": "Valid Parentheses",
            "difficulty": "Easy",
            "link": "https://leetcode.com/problems/valid-parentheses/",
        },
        {
            "title": "Daily Temperatures",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/daily-temperatures/",
        },
        {
            "title": "Largest Rectangle in Histogram",
            "difficulty": "Hard",
            "link": "https://leetcode.com/problems/largest-rectangle-in-histogram/",
        },
    ],
    "Trees": [
        {
            "title": "Binary Tree Level Order Traversal",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/binary-tree-level-order-traversal/",
        },
        {
            "title": "Validate Binary Search Tree",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/validate-binary-search-tree/",
        },
        {
            "title": "Lowest Common Ancestor of a Binary Tree",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-tree/",
        },
    ],
    "Graphs": [
        {
            "title": "Number of Islands",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/number-of-islands/",
        },
        {
            "title": "Course Schedule",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/course-schedule/",
        },
        {
            "title": "Word Ladder",
            "difficulty": "Hard",
            "link": "https://leetcode.com/problems/word-ladder/",
        },
    ],
    "Dynamic Programming": [
        {
            "title": "Climbing Stairs",
            "difficulty": "Easy",
            "link": "https://leetcode.com/problems/climbing-stairs/",
        },
        {
            "title": "Coin Change",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/coin-change/",
        },
        {
            "title": "Longest Increasing Subsequence",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/longest-increasing-subsequence/",
        },
    ],
    "Recursion": [
        {
            "title": "Subsets",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/subsets/",
        },
        {
            "title": "Combination Sum",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/combination-sum/",
        },
    ],
    "Sorting": [
        {
            "title": "Sort Colors",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/sort-colors/",
        },
        {
            "title": "Kth Largest Element in an Array",
            "difficulty": "Medium",
            "link": "https://leetcode.com/problems/kth-largest-element-in-an-array/",
        },
    ],
}


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_next_revision_interval_days(
    current_revision_count: int,
    confidence: int,
    difficulty: str,
) -> int:
    """Deterministic SM-2-inspired spaced repetition interval calculation."""
    if confidence <= 2:
        return 1

    if confidence == 3:
        idx = min(current_revision_count, len(SPACED_REPETITION_INTERVALS_DAYS) - 1)
        base_days = SPACED_REPETITION_INTERVALS_DAYS[idx]
    else:
        idx = min(current_revision_count + 1, len(SPACED_REPETITION_INTERVALS_DAYS) - 1)
        base_days = SPACED_REPETITION_INTERVALS_DAYS[idx]
        if confidence == 5 and current_revision_count >= 1:
            base_days = min(90, round(base_days * 1.25))

    if difficulty == "Hard" and base_days > 3:
        base_days = max(3, round(base_days * 0.8))

    return max(1, int(base_days))


def get_or_create_dsa_target(db: Session, user_id: int) -> DSATarget:
    target = db.scalar(select(DSATarget).where(DSATarget.user_id == user_id))
    if target is not None:
        return target

    user_settings = db.scalar(
        select(UserSettings).where(UserSettings.user_id == user_id)
    )
    default_daily = (
        min(50, max(1, user_settings.daily_dsa_goal))
        if user_settings is not None
        else 2
    )

    target = DSATarget(
        user_id=user_id,
        daily_target=default_daily,
        weekly_target=min(200, max(5, default_daily * 5)),
        monthly_target=min(1000, max(20, default_daily * 20)),
        total_target=150,
        target_easy_pct=30,
        target_medium_pct=50,
        target_hard_pct=20,
    )
    db.add(target)
    try:
        db.commit()
        db.refresh(target)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(DSATarget).where(DSATarget.user_id == user_id))
        if existing is None:
            raise
        return existing

    return target


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total_months = year * 12 + (month - 1) + delta
    return total_months // 12, (total_months % 12) + 1


def _compute_streaks(active_dates: set[date], today: date) -> tuple[int, int]:
    if not active_dates:
        return 0, 0

    # Current streak: allow today or yesterday as start of active streak
    cursor = today
    if cursor not in active_dates:
        cursor = today - timedelta(days=1)

    current_streak = 0
    while cursor in active_dates:
        current_streak += 1
        cursor -= timedelta(days=1)

    sorted_dates = sorted(active_dates)
    longest = 1
    run = 1
    for idx in range(1, len(sorted_dates)):
        if (sorted_dates[idx] - sorted_dates[idx - 1]).days == 1:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 1

    return current_streak, longest


def build_dsa_analytics(
    db: Session,
    user_id: int,
    now: datetime | None = None,
) -> DSAAnalyticsOverview:
    current_time = _to_utc(now or datetime.now(timezone.utc))
    today = current_time.date()

    target = get_or_create_dsa_target(db, user_id)

    problems = db.scalars(
        select(DSAProblem)
        .where(DSAProblem.user_id == user_id)
        .order_by(DSAProblem.created_at.desc(), DSAProblem.id.desc())
    ).all()

    completions = db.scalars(
        select(DSACompletion).where(DSACompletion.user_id == user_id)
    ).all()
    completion_by_problem: dict[int, datetime] = {
        comp.problem_id: _to_utc(comp.completed_at)
        for comp in completions
    }

    activities = db.scalars(
        select(Activity).where(
            Activity.user_id == user_id,
            Activity.activity_type.in_(
                [
                    "problem-solved",
                    "dsa-revision-completed",
                    "coding-profile-synced",
                ]
            ),
        )
    ).all()

    coding_profiles = db.scalars(
        select(CodingProfile).where(CodingProfile.user_id == user_id)
    ).all()
    external_profiles_solved = sum(p.total_solved or 0 for p in coding_profiles)

    # 1. Core counts
    total_tracked = len(problems)
    solved_problems = [p for p in problems if p.status == "Solved"]
    solved_count = len(solved_problems)
    attempted_count = sum(1 for p in problems if p.status == "Attempted")
    revision_status_count = sum(1 for p in problems if p.status == "Revision")
    completion_rate = (
        round((solved_count / total_tracked) * 100) if total_tracked > 0 else 0
    )

    # Effective completion date for each solved problem
    solved_events: list[tuple[datetime, DSAProblem]] = []
    for problem in solved_problems:
        comp_dt = completion_by_problem.get(problem.id) or _to_utc(problem.created_at)
        solved_events.append((comp_dt, problem))

    # 2. Topic-wise performance & weak topic detection
    by_topic: dict[str, list[DSAProblem]] = defaultdict(list)
    for problem in problems:
        topic_name = problem.topic.strip() or "Other"
        by_topic[topic_name].append(problem)

    topic_analysis: list[TopicPerformanceItem] = []
    weak_topics: list[WeakTopicItem] = []

    for topic_name, items in by_topic.items():
        t_total = len(items)
        t_solved = sum(1 for p in items if p.status == "Solved")
        t_attempted = sum(1 for p in items if p.status == "Attempted")
        t_revision = sum(1 for p in items if p.status == "Revision")
        t_easy = sum(1 for p in items if p.status == "Solved" and p.difficulty == "Easy")
        t_medium = sum(1 for p in items if p.status == "Solved" and p.difficulty == "Medium")
        t_hard = sum(1 for p in items if p.status == "Solved" and p.difficulty == "Hard")

        comp_ratio = t_solved / t_total if t_total > 0 else 0.0
        weighted_solved = t_easy * 1 + t_medium * 2 + t_hard * 3
        depth_ratio = min(1.0, weighted_solved / max(1, 2 * max(t_total, 3)))
        volume_factor = min(1.0, t_solved / 5.0)
        mastery_score = round(
            100 * (0.50 * comp_ratio + 0.30 * depth_ratio + 0.20 * volume_factor)
        )

        if mastery_score >= 75:
            strength_band = "Strong"
        elif mastery_score >= 45:
            strength_band = "Developing"
        else:
            strength_band = "Weak"

        topic_analysis.append(
            TopicPerformanceItem(
                topic=topic_name,
                total=t_total,
                solved=t_solved,
                attempted=t_attempted,
                revision=t_revision,
                easy_solved=t_easy,
                medium_solved=t_medium,
                hard_solved=t_hard,
                completion_rate=round(comp_ratio * 100),
                mastery_score=mastery_score,
                strength_band=strength_band,
            )
        )

        reasons: list[str] = []
        if comp_ratio < 0.60:
            reasons.append(
                f"Low completion rate ({t_solved}/{t_total} solved, {round(comp_ratio * 100)}%)."
            )
        if t_revision > 0 and (t_revision / t_total) >= 0.30:
            reasons.append(f"{t_revision} problem(s) currently marked for Revision.")
        if t_attempted > t_solved:
            reasons.append(f"More Attempted ({t_attempted}) than Solved ({t_solved}).")
        if t_solved > 0 and (t_medium + t_hard) == 0:
            reasons.append("Only Easy problems solved so far — add Medium practice.")
        if t_solved < 3:
            reasons.append(f"Low practice volume ({t_solved} solved; aim for at least 5).")

        if mastery_score < 60 or (t_revision / t_total) > 0.35 or t_attempted > t_solved:
            if t_revision > 0:
                action = f"Revise {t_revision} flagged {topic_name} problem(s) first, then solve 1 Medium problem."
            elif t_attempted > 0:
                action = f"Finish your {t_attempted} attempted {topic_name} problem(s) to close the gap."
            else:
                action = f"Solve 2–3 foundational Medium problems in {topic_name} to build pattern mastery."

            weak_topics.append(
                WeakTopicItem(
                    topic=topic_name,
                    mastery_score=mastery_score,
                    solved=t_solved,
                    total=t_total,
                    revision_count=t_revision,
                    reasons=reasons[:3],
                    recommended_action=action,
                )
            )

    topic_analysis.sort(key=lambda item: (-item.mastery_score, -item.solved, item.topic))
    weak_topics.sort(key=lambda item: (item.mastery_score, -item.revision_count, item.topic))

    tracked_topic_keys = {t.lower() for t in by_topic.keys()}
    uncovered_core_topics = [
        topic for topic in CORE_PLACEMENT_TOPICS if topic.lower() not in tracked_topic_keys
    ]

    # 3. Difficulty-wise performance vs student target mix
    target_pct_map = {
        "Easy": target.target_easy_pct,
        "Medium": target.target_medium_pct,
        "Hard": target.target_hard_pct,
    }
    difficulty_analysis: list[DifficultyPerformanceItem] = []
    for diff in ("Easy", "Medium", "Hard"):
        diff_items = [p for p in problems if p.difficulty == diff]
        d_solved = sum(1 for p in diff_items if p.status == "Solved")
        d_attempted = sum(1 for p in diff_items if p.status == "Attempted")
        d_revision = sum(1 for p in diff_items if p.status == "Revision")
        actual_share = round((d_solved / solved_count) * 100) if solved_count > 0 else 0
        target_share = target_pct_map[diff]
        difficulty_analysis.append(
            DifficultyPerformanceItem(
                difficulty=diff,
                tracked=len(diff_items),
                solved=d_solved,
                attempted=d_attempted,
                revision=d_revision,
                actual_share_percent=actual_share,
                target_share_percent=target_share,
                gap_percent=actual_share - target_share,
            )
        )

    # 4. Weekly progress (last 8 calendar weeks, Monday start)
    current_week_start = today - timedelta(days=today.weekday())
    weekly_buckets: list[tuple[date, date]] = []
    for offset in range(7, -1, -1):
        start_d = current_week_start - timedelta(weeks=offset)
        weekly_buckets.append((start_d, start_d + timedelta(days=6)))

    weekly_progress: list[WeeklyProgressPoint] = []
    for start_d, end_d in weekly_buckets:
        w_events = [p for dt, p in solved_events if start_d <= dt.date() <= end_d]
        weekly_progress.append(
            WeeklyProgressPoint(
                week_label=start_d.strftime("%b %d"),
                week_start=start_d.isoformat(),
                solved=len(w_events),
                target=target.weekly_target,
                easy=sum(1 for p in w_events if p.difficulty == "Easy"),
                medium=sum(1 for p in w_events if p.difficulty == "Medium"),
                hard=sum(1 for p in w_events if p.difficulty == "Hard"),
            )
        )

    # 5. Monthly progress (last 6 months)
    monthly_progress: list[MonthlyProgressPoint] = []
    for delta in range(-5, 1):
        y, m = _shift_month(today.year, today.month, delta)
        m_key = f"{y:04d}-{m:02d}"
        m_label = date(y, m, 1).strftime("%b %Y")
        m_events = [
            p for dt, p in solved_events if dt.year == y and dt.month == m
        ]
        monthly_progress.append(
            MonthlyProgressPoint(
                month_label=m_label,
                month_key=m_key,
                solved=len(m_events),
                target=target.monthly_target,
                easy=sum(1 for p in m_events if p.difficulty == "Easy"),
                medium=sum(1 for p in m_events if p.difficulty == "Medium"),
                hard=sum(1 for p in m_events if p.difficulty == "Hard"),
            )
        )

    # 6. Coding consistency (last 30 days)
    solved_by_day: dict[date, int] = defaultdict(int)
    for dt, _ in solved_events:
        solved_by_day[dt.date()] += 1

    activity_by_day: dict[date, int] = defaultdict(int)
    for act in activities:
        act_day = _to_utc(act.created_at).date()
        activity_by_day[act_day] += 1

    # Also include revision dates as active coding days
    for problem in problems:
        if problem.last_revised_at is not None:
            rev_day = _to_utc(problem.last_revised_at).date()
            activity_by_day[rev_day] += 1

    all_active_dates = set(solved_by_day.keys()) | set(activity_by_day.keys())
    current_streak, longest_streak = _compute_streaks(all_active_dates, today)

    daily_series_30d: list[DailyConsistencyPoint] = []
    active_days_30 = 0
    active_days_7 = 0
    solved_last_7 = 0
    solved_last_30 = 0

    for offset in range(29, -1, -1):
        d = today - timedelta(days=offset)
        day_solved = solved_by_day.get(d, 0)
        day_acts = max(day_solved, activity_by_day.get(d, 0))
        if day_acts > 0:
            active_days_30 += 1
            if offset < 7:
                active_days_7 += 1
        solved_last_30 += day_solved
        if offset < 7:
            solved_last_7 += day_solved

        daily_series_30d.append(
            DailyConsistencyPoint(
                date=d.isoformat(),
                label=d.strftime("%b %d"),
                solved=day_solved,
                activities=day_acts,
            )
        )

    solved_today = solved_by_day.get(today, 0)
    consistency_score = round(
        (active_days_30 / 30.0) * 70.0 + min(1.0, active_days_7 / 5.0) * 30.0
    )

    consistency = CodingConsistencyMetrics(
        consistency_score=consistency_score,
        active_days_last_7=active_days_7,
        active_days_last_30=active_days_30,
        current_streak_days=current_streak,
        longest_streak_days=longest_streak,
        solved_today=solved_today,
        solved_last_7_days=solved_last_7,
        solved_last_30_days=solved_last_30,
        daily_series_30d=daily_series_30d,
    )

    # 7. Target progress summary
    current_month_solved = monthly_progress[-1].solved if monthly_progress else 0
    current_week_solved = weekly_progress[-1].solved if weekly_progress else 0

    def _pct(done: int, goal: int) -> int:
        return min(100, round((done / goal) * 100)) if goal > 0 else 0

    target_progress = [
        TargetProgressItem(
            label="Daily target",
            completed=solved_today,
            target=target.daily_target,
            progress_percent=_pct(solved_today, target.daily_target),
        ),
        TargetProgressItem(
            label="Weekly target",
            completed=current_week_solved,
            target=target.weekly_target,
            progress_percent=_pct(current_week_solved, target.weekly_target),
        ),
        TargetProgressItem(
            label="Monthly target",
            completed=current_month_solved,
            target=target.monthly_target,
            progress_percent=_pct(current_month_solved, target.monthly_target),
        ),
        TargetProgressItem(
            label="Overall DSA goal",
            completed=solved_count,
            target=target.total_target,
            progress_percent=_pct(solved_count, target.total_target),
        ),
    ]

    # 8. Spaced Repetition & Revision Queue
    revision_queue: list[RevisionQueueItem] = []
    for problem in problems:
        if problem.status == "Attempted" and problem.next_revision_at is None:
            continue

        if problem.next_revision_at is not None:
            due_at = _to_utc(problem.next_revision_at)
            reason = (
                f"Scheduled spaced-repetition review (revision #{problem.revision_count + 1})."
            )
        elif problem.status == "Revision":
            due_at = current_time
            reason = "Marked as Revision — due for immediate recall practice."
        else:
            # Solved problem without an explicit schedule yet: derive from completion date
            base_dt = completion_by_problem.get(problem.id) or _to_utc(problem.created_at)
            initial_days = INITIAL_REVISION_DAYS_BY_DIFFICULTY.get(problem.difficulty, 3)
            due_at = base_dt + timedelta(days=initial_days)
            reason = (
                f"Initial spaced-repetition check ({initial_days}d after solving {problem.difficulty} problem)."
            )

        days_until_due = (due_at.date() - today).days
        if days_until_due < 0:
            urgency = "Overdue"
        elif days_until_due == 0:
            urgency = "Due today"
        elif days_until_due <= 7:
            urgency = "Upcoming"
        else:
            continue

        revision_queue.append(
            RevisionQueueItem(
                problem_id=problem.id,
                title=problem.title,
                topic=problem.topic,
                difficulty=problem.difficulty,
                status=problem.status,
                problem_link=problem.problem_link,
                revision_count=problem.revision_count,
                confidence_level=problem.confidence_level,
                last_revised_at=(
                    _to_utc(problem.last_revised_at)
                    if problem.last_revised_at is not None
                    else None
                ),
                next_revision_at=due_at,
                urgency=urgency,
                days_until_due=days_until_due,
                reason=reason,
            )
        )

    revision_queue.sort(key=lambda item: (item.days_until_due, item.revision_count, item.problem_id))
    due_revisions_count = sum(
        1 for item in revision_queue if item.urgency in ("Overdue", "Due today")
    )

    # 9. Personalized Problem Recommendations
    recommendations: list[ProblemRecommendationItem] = []
    tracked_titles_lower = {p.title.strip().lower() for p in problems}

    # Priority A: Unfinished Attempted problems (up to 2)
    attempted_problems = [p for p in problems if p.status == "Attempted"]
    for problem in attempted_problems[:2]:
        recommendations.append(
            ProblemRecommendationItem(
                kind="existing_problem",
                problem_id=problem.id,
                title=problem.title,
                topic=problem.topic,
                difficulty=problem.difficulty,
                problem_link=problem.problem_link,
                priority="High",
                reason=f"Already attempted in {problem.topic} — completing unfinished problems boosts retention fastest.",
            )
        )

    # Priority B: Overdue revision problems (up to 2)
    for rev in revision_queue:
        if rev.urgency in ("Overdue", "Due today") and len(recommendations) < 4:
            recommendations.append(
                ProblemRecommendationItem(
                    kind="existing_problem",
                    problem_id=rev.problem_id,
                    title=rev.title,
                    topic=rev.topic,
                    difficulty=rev.difficulty,
                    problem_link=rev.problem_link,
                    priority="High",
                    reason=f"{rev.urgency} for spaced-repetition recall in {rev.topic}.",
                )
            )

    # Priority C: Target weak topics and uncovered core placement topics with curated classics
    # Prefer the difficulty tier most below the student's target share
    under_target_diff = min(difficulty_analysis, key=lambda d: d.gap_percent).difficulty

    candidate_topics: list[tuple[str, str]] = [
        (wt.topic, f"Weak topic ({wt.mastery_score}% mastery) — strengthens {wt.topic} depth.")
        for wt in weak_topics[:3]
    ]
    for uncovered in uncovered_core_topics[:4]:
        candidate_topics.append(
            (uncovered, f"Core interview topic with 0 tracked problems so far.")
        )

    seen_rec_titles = {r.title.strip().lower() for r in recommendations}
    for topic_name, rationale in candidate_topics:
        if len(recommendations) >= 8:
            break
        catalog_items = PRACTICE_CATALOG.get(topic_name, [])
        # Sort so preferred difficulty comes first
        ordered_items = sorted(
            catalog_items,
            key=lambda item: (0 if item["difficulty"] == under_target_diff else 1),
        )
        for suggestion in ordered_items:
            title_key = suggestion["title"].strip().lower()
            if title_key in tracked_titles_lower or title_key in seen_rec_titles:
                continue
            seen_rec_titles.add(title_key)
            recommendations.append(
                ProblemRecommendationItem(
                    kind="practice_suggestion",
                    problem_id=None,
                    title=suggestion["title"],
                    topic=topic_name,
                    difficulty=suggestion["difficulty"],
                    problem_link=suggestion["link"],
                    priority="Medium" if topic_name in {w.topic for w in weak_topics} else "Normal",
                    reason=rationale,
                )
            )
            break

    # 10. Transparent Metric Methodology
    methodology = [
        MetricMethodologyItem(
            metric="Topic Mastery Score (0–100)",
            formula="50% × (Solved / Tracked) + 30% × Difficulty Depth + 20% × min(1, Solved / 5)",
            explanation=(
                "Balances completion accuracy, problem difficulty depth (Easy=1, Medium=2, Hard=3), "
                "and sufficient practice volume (5+ solved problems) so solving 1 Easy problem never inflates mastery to 100%."
            ),
        ),
        MetricMethodologyItem(
            metric="Weak-Topic Detection",
            formula="Mastery < 60 OR Revision Share > 35% OR Attempted > Solved",
            explanation=(
                "Flags tracked topics where accuracy, recall stability, or difficulty depth need focused work, "
                "and separately lists untouched core placement topics."
            ),
        ),
        MetricMethodologyItem(
            metric="Coding Consistency Score (0–100)",
            formula="70% × (Active Days in Last 30d / 30) + 30% × min(1, Active Days in Last 7d / 5)",
            explanation=(
                "Rewards steady daily practice over 30 days (70% weight) plus recent weekly momentum (30% weight, capped at 5+ active days/week). "
                "Uses real problem completions, spaced-repetition reviews, and coding profile syncs."
            ),
        ),
        MetricMethodologyItem(
            metric="Spaced Repetition Schedule",
            formula="Intervals: 1d → 3d → 7d → 14d → 30d → 60d (adjusted by 1–5 confidence & difficulty)",
            explanation=(
                "Rating a review 1–2 resets the interval to 1 day for rapid re-learning; rating 3 holds the current step; "
                "rating 4–5 expands the interval (Hard problems scale by 0.8× for tighter retention)."
            ),
        ),
    ]

    return DSAAnalyticsOverview(
        total_tracked=total_tracked,
        solved_count=solved_count,
        attempted_count=attempted_count,
        revision_status_count=revision_status_count,
        completion_rate=completion_rate,
        external_profiles_solved=external_profiles_solved,
        due_revisions_count=due_revisions_count,
        targets=DSATargetResponse.model_validate(target),
        target_progress=target_progress,
        topic_analysis=topic_analysis,
        weak_topics=weak_topics,
        uncovered_core_topics=uncovered_core_topics,
        difficulty_analysis=difficulty_analysis,
        weekly_progress=weekly_progress,
        monthly_progress=monthly_progress,
        consistency=consistency,
        revision_queue=revision_queue,
        recommendations=recommendations,
        methodology=methodology,
    )
