from datetime import date, datetime, timedelta, timezone
import unittest
from urllib.parse import urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.data.preparation_curriculum import (
    ALL_TRACKS,
    DSA_TOPICS,
    PROBLEMS_BY_KEY,
    RESOURCES_BY_KEY,
)
from app.database import engine, get_db
from app.main import app
from app.models.coding_profile import CodingProfile
from app.models.daily_task import DailyTask
from app.models.dsa_problem import DSAProblem
from app.models.preparation import CodingProblemAttempt, TopicResourceProgress
from app.models.user import User


class TestPhase4PreparationAndProgressAPI(unittest.TestCase):
    """Transactional integration tests for PlacementPath 2.0 Phase 4."""

    def setUp(self) -> None:
        assert engine is not None, "DATABASE_URL must be configured."
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(
            bind=self.connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

        self.user_a = User(
            name="Phase4 Student A",
            email="test_phase4_a@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Software Engineer",
        )
        self.user_b = User(
            name="Phase4 Student B",
            email="test_phase4_b@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Data Analyst",
        )
        self.db.add_all([self.user_a, self.user_b])
        self.db.commit()

        self.headers_a = {
            "Authorization": f"Bearer {create_access_token(self.user_a.id)}"
        }
        self.headers_b = {
            "Authorization": f"Bearer {create_access_token(self.user_b.id)}"
        }

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()

    @classmethod
    def tearDownClass(cls) -> None:
        if engine is not None:
            engine.dispose()

    def test_curriculum_catalogue_integrity_and_deep_urls(self) -> None:
        """All 6 tracks, 17 DSA topics, and every resource/problem URL must be specific & valid."""
        self.assertEqual(len(ALL_TRACKS), 6)
        self.assertEqual(len(DSA_TOPICS), 17)
        self.assertGreaterEqual(len(PROBLEMS_BY_KEY), 50)

        platforms_present = {p.platform for p in PROBLEMS_BY_KEY.values()}
        self.assertTrue({"LeetCode", "HackerRank", "GeeksforGeeks"}.issubset(platforms_present))

        for spec in PROBLEMS_BY_KEY.values():
            parsed = urlparse(spec.url)
            self.assertEqual(parsed.scheme, "https", f"{spec.problem_key} must use HTTPS")
            self.assertNotIn(parsed.path.strip(), ("", "/"), f"{spec.problem_key} cannot be a homepage")

        for res_key, (_, res) in RESOURCES_BY_KEY.items():
            if res.url is None:
                continue
            parsed = urlparse(res.url)
            self.assertEqual(parsed.scheme, "https", f"{res_key} must use HTTPS")
            self.assertNotIn(parsed.path.strip(), ("", "/"), f"{res_key} cannot be a homepage")

    def test_requires_authentication(self) -> None:
        self.assertIn(self.client.get("/preparation/overview").status_code, (401, 403))
        self.assertIn(self.client.get("/preparation/tracks/dsa").status_code, (401, 403))
        self.assertIn(self.client.get("/progress/unified").status_code, (401, 403))
        self.assertIn(self.client.get("/preparation/mentor-context").status_code, (401, 403))
        self.assertIn(
            self.client.post(
                "/preparation/attempts",
                json={"problem_key": "lc-group-anagrams", "attempt_status": "solved_independently"},
            ).status_code,
            (401, 403),
        )

    def test_topic_progression_focus_level_and_resource_completion(self) -> None:
        # Experienced student selects Hashing & Intermediate level without starting from zero
        res_focus = self.client.put(
            "/preparation/tracks/dsa/focus",
            json={"topic_slug": "dsa-hashing", "level": "Intermediate"},
            headers=self.headers_a,
        )
        self.assertEqual(res_focus.status_code, 200, res_focus.text)
        body = res_focus.json()
        self.assertEqual(body["current_topic_slug"], "dsa-hashing")
        self.assertEqual(body["current_level"], "Intermediate")

        # Complete Hashing concept resource -> updates topic mastery
        res_toggle = self.client.post(
            "/preparation/resources/toggle",
            json={
                "track_slug": "dsa",
                "topic_slug": "dsa-hashing",
                "resource_key": "dsa-hash-res-1",
                "completed": True,
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_toggle.status_code, 200, res_toggle.text)
        toggled = res_toggle.json()
        self.assertTrue(toggled["completed"])
        self.assertGreater(toggled["topic_mastery"]["concept_score"], 0)
        self.assertEqual(toggled["topic_mastery"]["classification"], "Learning")

    def test_granular_attempts_revision_scheduling_and_zero_double_counting(self) -> None:
        # 1. Attempted unable -> schedules tomorrow + recommends prerequisites & easier problem
        res_unable = self.client.post(
            "/preparation/attempts",
            json={
                "problem_key": "lc-subarray-sum-k",
                "attempt_status": "attempted_unable",
                "time_spent_minutes": 30,
                "assistance_required": "none",
                "personal_difficulty": 5,
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_unable.status_code, 201, res_unable.text)
        b_unable = res_unable.json()
        self.assertFalse(b_unable["unique_solved_incremented"])
        self.assertIsNotNone(b_unable["prerequisite_recommendation"])
        self.assertIsNotNone(b_unable["easier_problem_recommendation"])
        self.assertEqual(b_unable["easier_problem_recommendation"]["difficulty"], "Easy")

        # 2. Assisted solution (solved_with_hints) on Group Anagrams -> 3-day revision & +1 unique solved
        res_hints = self.client.post(
            "/preparation/attempts",
            json={
                "problem_key": "lc-group-anagrams",
                "attempt_status": "solved_with_hints",
                "time_spent_minutes": 25,
                "assistance_required": "hints",
                "personal_difficulty": 4,
                "approach_used": "Sorted string key HashMap",
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_hints.status_code, 201, res_hints.text)
        b_hints = res_hints.json()
        self.assertTrue(b_hints["unique_solved_incremented"])
        self.assertEqual(b_hints["attempt"]["attempt_number"], 1)
        self.assertIn("3 days", b_hints["revision_schedule_note"])

        # Check My Progress: 1 unique solved, 0 independent, 1 assisted
        prog1 = self.client.get("/progress/unified", headers=self.headers_a).json()
        self.assertEqual(prog1["unique_coding_problems_solved"], 1)
        self.assertEqual(prog1["independently_solved_count"], 0)
        self.assertEqual(prog1["assisted_solutions_count"], 1)
        self.assertEqual(prog1["total_coding_attempts"], 2)

        # 3. Reattempt SAME problem independently -> attempt #2, 7-day revision, ZERO double counting!
        res_indep = self.client.post(
            "/preparation/attempts",
            json={
                "problem_key": "lc-group-anagrams",
                "attempt_status": "solved_independently",
                "time_spent_minutes": 15,
                "assistance_required": "none",
                "personal_difficulty": 2,
                "approach_used": "26-char frequency tuple key",
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_indep.status_code, 201, res_indep.text)
        b_indep = res_indep.json()
        self.assertFalse(b_indep["unique_solved_incremented"])
        self.assertEqual(b_indep["attempt"]["attempt_number"], 2)
        self.assertIn("7 days", b_indep["revision_schedule_note"])

        # 4. Subsequent independent reattempt escalates interval to 14 days!
        res_indep_2 = self.client.post(
            "/preparation/attempts",
            json={
                "problem_key": "lc-group-anagrams",
                "attempt_status": "solved_independently",
                "time_spent_minutes": 12,
                "assistance_required": "none",
                "personal_difficulty": 1,
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_indep_2.status_code, 201, res_indep_2.text)
        self.assertIn("14 days", res_indep_2.json()["revision_schedule_note"])
        self.assertFalse(res_indep_2.json()["unique_solved_incremented"])

        # Verify My Progress upgraded Group Anagrams to Independent WITHOUT incrementing unique solved!
        prog2 = self.client.get("/progress/unified", headers=self.headers_a).json()
        self.assertEqual(prog2["unique_coding_problems_solved"], 1)
        self.assertEqual(prog2["independently_solved_count"], 1)
        self.assertEqual(prog2["assisted_solutions_count"], 0)
        self.assertEqual(prog2["total_coding_attempts"], 4)

        # Verify full attempt history preserved
        hist = self.client.get("/preparation/attempts/lc-group-anagrams", headers=self.headers_a).json()
        self.assertEqual(len(hist), 3)

    def test_bidirectional_dashboard_and_preparation_sync_and_time_cap(self) -> None:
        # Seed a pending Today's Preparation Plan task matching Group Anagrams
        today_task = DailyTask(
            user_id=self.user_a.id,
            title="Group Anagrams",
            due_date=date.today(),
            completed=False,
            status="pending",
            category="DSA – Hashing",
            track_slug="dsa",
            topic="Hashing",
            difficulty="Medium",
            estimated_minutes=25,
            platform="LeetCode",
            resource_url="https://leetcode.com/problems/group-anagrams/",
            source_catalog_key="dsa-group-anagrams",
            ai_generated=True,
        )
        # Seed a pending Dashboard task matching a curriculum resource (Microsoft Learn AI Fundamentals)
        ai_task = DailyTask(
            user_id=self.user_a.id,
            title="Introduction to AI Concepts",
            due_date=date.today(),
            completed=False,
            status="pending",
            category="Technical Skills – AI",
            track_slug="ai_tech",
            topic="AI Fundamentals",
            difficulty="Beginner",
            estimated_minutes=35,
            platform="Microsoft Learn",
            resource_url="https://learn.microsoft.com/en-us/training/modules/get-started-ai-fundamentals/",
            source_catalog_key="tech-intro-ai",
            ai_generated=True,
        )
        self.db.add_all([today_task, ai_task])
        self.db.commit()

        # Direction A: Recording attempt in My Preparation completes matching Dashboard task
        res_att = self.client.post(
            "/preparation/attempts",
            json={
                "problem_key": "lc-group-anagrams",
                "attempt_status": "solved_independently",
                "time_spent_minutes": 20,
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_att.status_code, 201)
        self.assertEqual(res_att.json()["dashboard_tasks_synced"], 1)
        self.db.refresh(today_task)
        self.assertTrue(today_task.completed)

        # Direction B: Completing Dashboard task syncs matching TopicResourceProgress in My Preparation
        res_dash = self.client.patch(
            f"/dashboard/tasks/{ai_task.id}/action",
            json={"action": "complete"},
            headers=self.headers_a,
        )
        self.assertEqual(res_dash.status_code, 200)
        res_prog = self.db.scalar(
            select(TopicResourceProgress).where(
                TopicResourceProgress.user_id == self.user_a.id,
                TopicResourceProgress.resource_key == "ai-fund-1",
            )
        )
        self.assertIsNotNone(res_prog)
        self.assertTrue(res_prog.completed)

        # Confirm Dashboard daily study budget cap still strictly enforced
        plan = self.client.post("/dashboard/today/generate", headers=self.headers_a).json()
        self.assertLessEqual(plan["total_planned_minutes"], plan["daily_study_minutes"])

    def test_development_milestones_communication_sessions_isolation_and_external_separation(self) -> None:
        # Preserve existing pre-Phase 4 DSAProblem + separate external LeetCode profile
        self.db.add_all(
            [
                DSAProblem(
                    user_id=self.user_a.id,
                    title="Two Sum",
                    topic="Arrays",
                    difficulty="Easy",
                    status="Solved",
                    problem_link="https://leetcode.com/problems/two-sum/",
                ),
                CodingProfile(
                    user_id=self.user_a.id,
                    platform="leetcode",
                    username="student_a_lc",
                    total_solved=120,
                    sync_mode="auto_public",
                    last_sync_status="synced",
                    last_synced=datetime.now(timezone.utc),
                ),
            ]
        )
        self.db.commit()

        # Development milestone create + complete + isolation check
        ms_res = self.client.post(
            "/preparation/development/milestones",
            json={
                "topic_slug": "dev-backend",
                "project_name": "PlacementPath",
                "milestone_title": "Implement transactional Phase 4 tests",
                "repository_url": "https://github.com/dharmanavarsha02/PlacementPath",
                "status": "in_progress",
            },
            headers=self.headers_a,
        )
        self.assertEqual(ms_res.status_code, 201, ms_res.text)
        ms_id = ms_res.json()["id"]

        # User B cannot update or delete User A's milestone
        self.assertEqual(
            self.client.patch(
                f"/preparation/development/milestones/{ms_id}",
                json={"status": "completed"},
                headers=self.headers_b,
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(
                f"/preparation/development/milestones/{ms_id}",
                headers=self.headers_b,
            ).status_code,
            404,
        )

        # User A completes milestone
        self.assertEqual(
            self.client.patch(
                f"/preparation/development/milestones/{ms_id}",
                json={"status": "completed"},
                headers=self.headers_a,
            ).status_code,
            200,
        )

        # Communication practice session
        comm_res = self.client.post(
            "/preparation/communication/sessions",
            json={
                "topic_slug": "comm-jam",
                "prompt_title": "60s JAM on Clean Architecture",
                "duration_minutes": 15,
                "confidence_rating": 4,
                "improvement_notes": "Keep closing summary concise",
            },
            headers=self.headers_a,
        )
        self.assertEqual(comm_res.status_code, 201, comm_res.text)

        # Check My Progress separates manual (1 solved) vs external (120 synced) cleanly
        prog = self.client.get("/progress/unified", headers=self.headers_a).json()
        self.assertEqual(prog["unique_coding_problems_solved"], 1)
        self.assertEqual(prog["development_milestones_completed"], 1)
        self.assertEqual(prog["communication_sessions_logged"], 1)
        self.assertEqual(len(prog["external_profiles"]), 1)
        self.assertEqual(prog["external_profiles"][0]["total_solved"], 120)
        self.assertIn("double counting", prog["external_sync_disclaimer"].lower())

        # Check Phase 5 AI Mentor Context endpoint returns complete structured student data
        ctx = self.client.get("/preparation/mentor-context", headers=self.headers_a)
        self.assertEqual(ctx.status_code, 200, ctx.text)
        ctx_body = ctx.json()
        self.assertTrue(ctx_body["deterministic_planning_ready"])
        self.assertEqual(len(ctx_body["topic_progress_summary"]), 17)
        self.assertEqual(ctx_body["target_role"], "Software Engineer")
