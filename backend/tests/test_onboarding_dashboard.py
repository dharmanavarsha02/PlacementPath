from datetime import date, datetime, timedelta, timezone
import unittest
from urllib.parse import urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.data.resource_catalog import RESOURCE_CATALOG
from app.database import engine, get_db
from app.main import app
from app.models.activity import Activity
from app.models.coding_profile import CodingProfile
from app.models.daily_task import DailyTask
from app.models.dsa_problem import DSAProblem
from app.models.roadmap_task import RoadmapTask
from app.models.skill import Skill
from app.models.user import User


class TestOnboardingAndDashboardAPI(unittest.TestCase):
    """Transactional integration tests for PlacementPath 2.0 Phase 3."""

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
            name="Phase3 Student A",
            email="test_phase3_a@example.com",
            hashed_password=hash_password("TestPass123!"),
        )
        self.user_b = User(
            name="Phase3 Student B",
            email="test_phase3_b@example.com",
            hashed_password=hash_password("TestPass123!"),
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

    def test_requires_authentication(self) -> None:
        self.assertIn(self.client.get("/onboarding/profile").status_code, (401, 403))
        self.assertIn(self.client.put("/onboarding/profile", json={}).status_code, (401, 403))
        self.assertIn(self.client.post("/onboarding/complete").status_code, (401, 403))
        self.assertIn(self.client.get("/dashboard/today").status_code, (401, 403))
        self.assertIn(self.client.post("/dashboard/today/generate").status_code, (401, 403))
        self.assertIn(
            self.client.put(
                "/dashboard/today/customize",
                json={"daily_study_minutes": 90, "enabled_tracks": ["dsa"]},
            ).status_code,
            (401, 403),
        )
        self.assertIn(
            self.client.post("/dashboard/tasks", json={"title": "Test"}).status_code,
            (401, 403),
        )

    def test_complete_onboarding_preserves_existing_data_and_uses_verified_urls(self) -> None:
        # Pre-seed existing student data (must NEVER be deleted or overwritten)
        existing_prob = DSAProblem(
            user_id=self.user_a.id,
            title="Two Sum",
            topic="Arrays",
            difficulty="Easy",
            status="Solved",
            problem_link="https://leetcode.com/problems/two-sum/",
        )
        existing_skill = Skill(
            user_id=self.user_a.id,
            skill_name="Java",
            proficiency=75,
            status="Learning",
        )
        existing_roadmap = RoadmapTask(
            user_id=self.user_a.id,
            week_number=1,
            title="Master Arrays and Hashing",
            completed=True,
        )
        self.db.add_all([existing_prob, existing_skill, existing_roadmap])
        self.db.commit()

        # Check initial onboarding profile detects existing data
        res_get = self.client.get("/onboarding/profile", headers=self.headers_a)
        self.assertEqual(res_get.status_code, 200, res_get.text)
        init_profile = res_get.json()
        self.assertFalse(init_profile["onboarding_completed"])
        self.assertTrue(init_profile["has_existing_data"])

        # Complete onboarding (skipping optional external_profiles)
        target_date = (date.today() + timedelta(days=90)).isoformat()
        payload = {
            "name": "Phase3 Student A",
            "college": "State Engineering College",
            "degree": "B.Tech",
            "branch": "Computer Science",
            "graduation_year": 2027,
            "current_academic_year": "3rd Year",
            "cgpa": 8.6,
            "target_role": "Software Engineer",
            "target_placement_date": target_date,
            "preferred_industries": ["Product SaaS", "Cloud & DevTools"],
            "expected_salary_range": "10-16 LPA",
            "opportunity_preference": "Both",
            "skill_assessment": {
                "programming_languages": ["Java", "Python"],
                "dsa_level": "Intermediate",
                "development_level": "Intermediate",
                "ai_tech_level": "Beginner",
                "aptitude_level": "Beginner",
                "communication_level": "Intermediate",
            },
            "daily_study_minutes": 90,
            "preferred_study_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
            "enabled_tracks": ["dsa", "aptitude", "development", "core_cs"],
            "priority_subjects": ["DSA & Problem Solving", "DBMS & SQL"],
            "onboarding_step": 5,
        }

        res_complete = self.client.post(
            "/onboarding/complete",
            json=payload,
            headers=self.headers_a,
        )
        self.assertEqual(res_complete.status_code, 200, res_complete.text)
        done = res_complete.json()
        self.assertTrue(done["onboarding_completed"])
        self.assertGreaterEqual(done["today_tasks_created"], 2)
        self.assertGreaterEqual(done["roadmap_tasks_created"], 1)

        # Verify existing data was strictly preserved (Java not duplicated, Two Sum untouched)
        probs = list(
            self.db.scalars(select(DSAProblem).where(DSAProblem.user_id == self.user_a.id)).all()
        )
        self.assertEqual(len(probs), 1)
        self.assertEqual(probs[0].title, "Two Sum")

        skills = list(
            self.db.scalars(select(Skill).where(Skill.user_id == self.user_a.id)).all()
        )
        java_skills = [s for s in skills if s.skill_name.lower() == "java"]
        self.assertEqual(len(java_skills), 1)
        self.assertEqual(java_skills[0].proficiency, 75)
        self.assertTrue(any(s.skill_name.lower() == "python" for s in skills))

        # Verify Today's Command Centre returns real catalog URLs & placement countdown
        res_today = self.client.get("/dashboard/today", headers=self.headers_a)
        self.assertEqual(res_today.status_code, 200, res_today.text)
        today_body = res_today.json()
        self.assertTrue(today_body["onboarding_completed"])
        self.assertEqual(today_body["target_role"], "Software Engineer")
        self.assertEqual(today_body["days_until_placement"], 90)
        self.assertEqual(today_body["daily_study_minutes"], 90)
        self.assertGreaterEqual(len(today_body["tasks"]), 2)

        allowed_urls = {item.resource_url for item in RESOURCE_CATALOG if item.resource_url}
        for task in today_body["tasks"]:
            if task["resource_url"]:
                self.assertIn(task["resource_url"], allowed_urls)

    def test_daily_task_actions_and_dsa_revision_sync(self) -> None:
        # Seed an overdue DSA revision problem so it gets scheduled into today's plan
        overdue_prob = DSAProblem(
            user_id=self.user_a.id,
            title="Group Anagrams",
            topic="Hashing",
            difficulty="Medium",
            status="Solved",
            problem_link="https://leetcode.com/problems/group-anagrams/",
            revision_count=1,
            next_revision_at=datetime.now(timezone.utc) - timedelta(days=2),
        )
        self.db.add(overdue_prob)
        self.db.commit()

        # Generate today's plan
        res_gen = self.client.post("/dashboard/today/generate", headers=self.headers_a)
        self.assertEqual(res_gen.status_code, 200, res_gen.text)
        plan = res_gen.json()
        tasks = plan["tasks"]
        self.assertGreaterEqual(len(tasks), 3)

        # Overdue revision task should be included
        rev_task = next((t for t in tasks if t["source_problem_id"] == overdue_prob.id), None)
        self.assertIsNotNone(rev_task, "Overdue DSA revision should appear in Today's Preparation Plan.")

        # 1. Complete the revision task -> updates completion stats, logs Activity, increments revision_count
        res_done = self.client.patch(
            f"/dashboard/tasks/{rev_task['id']}/action",
            json={"action": "complete"},
            headers=self.headers_a,
        )
        self.assertEqual(res_done.status_code, 200, res_done.text)
        self.assertTrue(res_done.json()["completed"])
        self.assertEqual(res_done.json()["status"], "completed")

        self.db.refresh(overdue_prob)
        self.assertEqual(overdue_prob.revision_count, 2)
        self.assertIsNotNone(overdue_prob.last_revised_at)

        activities = list(
            self.db.scalars(select(Activity).where(Activity.user_id == self.user_a.id)).all()
        )
        self.assertTrue(any(a.activity_type == "task-completed" for a in activities))

        # 2. Undo completion
        res_undo = self.client.patch(
            f"/dashboard/tasks/{rev_task['id']}/action",
            json={"action": "undo"},
            headers=self.headers_a,
        )
        self.assertEqual(res_undo.status_code, 200)
        self.assertFalse(res_undo.json()["completed"])
        self.assertEqual(res_undo.json()["status"], "pending")

        # 3. Reschedule second task to tomorrow
        other_task = next(t for t in tasks if t["id"] != rev_task["id"])
        res_resched = self.client.patch(
            f"/dashboard/tasks/{other_task['id']}/action",
            json={"action": "reschedule"},
            headers=self.headers_a,
        )
        self.assertEqual(res_resched.status_code, 200)
        self.assertEqual(res_resched.json()["due_date"], (date.today() + timedelta(days=1)).isoformat())

        # 4. Skip third task
        third_task = next(t for t in tasks if t["id"] not in (rev_task["id"], other_task["id"]))
        res_skip = self.client.patch(
            f"/dashboard/tasks/{third_task['id']}/action",
            json={"action": "skip"},
            headers=self.headers_a,
        )
        self.assertEqual(res_skip.status_code, 200)
        self.assertEqual(res_skip.json()["status"], "skipped")

        # Verify Dashboard excludes rescheduled task and skipped task from active_count
        after = self.client.get("/dashboard/today", headers=self.headers_a).json()
        task_ids_today = {t["id"] for t in after["tasks"]}
        self.assertNotIn(other_task["id"], task_ids_today)
        self.assertIn(third_task["id"], task_ids_today)
        self.assertEqual(
            after["active_count"],
            sum(1 for t in after["tasks"] if t["status"] != "skipped"),
        )

    def test_customize_plan_preserves_completed_and_respects_tracks(self) -> None:
        plan = self.client.post("/dashboard/today/generate", headers=self.headers_a).json()
        first_task = plan["tasks"][0]
        self.client.patch(
            f"/dashboard/tasks/{first_task['id']}/action",
            json={"action": "complete"},
            headers=self.headers_a,
        )

        res_custom = self.client.put(
            "/dashboard/today/customize",
            json={
                "daily_study_minutes": 60,
                "enabled_tracks": ["dsa", "core_cs"],
                "regenerate_today": True,
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_custom.status_code, 200, res_custom.text)
        updated = res_custom.json()
        self.assertEqual(updated["daily_study_minutes"], 60)
        self.assertEqual(updated["enabled_tracks"], ["dsa", "core_cs"])
        # Previously completed task must remain preserved
        self.assertTrue(any(t["id"] == first_task["id"] and t["completed"] for t in updated["tasks"]))
        # Newly generated pending tasks must belong only to selected tracks
        for task in updated["tasks"]:
            if not task["completed"] and task["track_slug"]:
                self.assertIn(task["track_slug"], {"dsa", "core_cs"})

    def test_manual_vs_external_dsa_progress_separation(self) -> None:
        self.db.add_all(
            [
                DSAProblem(
                    user_id=self.user_a.id,
                    title="Valid Anagram",
                    topic="Strings",
                    difficulty="Easy",
                    status="Solved",
                ),
                DSAProblem(
                    user_id=self.user_a.id,
                    title="Subarray Sum Equals K",
                    topic="Hashing",
                    difficulty="Medium",
                    status="Solved",
                ),
                CodingProfile(
                    user_id=self.user_a.id,
                    platform="leetcode",
                    username="sample_student",
                    total_solved=42,
                    easy_solved=25,
                    medium_solved=15,
                    hard_solved=2,
                    sync_mode="auto_public",
                    last_sync_status="synced",
                    last_synced=datetime.now(timezone.utc),
                ),
            ]
        )
        self.db.commit()

        res = self.client.get("/dashboard/today", headers=self.headers_a)
        self.assertEqual(res.status_code, 200, res.text)
        weekly = res.json()["weekly_summary"]
        self.assertEqual(weekly["manually_logged_dsa_solved"], 2)
        self.assertEqual(weekly["external_synced_dsa_solved"], 42)
        self.assertIn("synced", weekly["external_sync_note"].lower())

        mentor = res.json()["mentor_advice"]
        self.assertIn(mentor["provider_mode"], {"deterministic_fallback", "gemini", "openai"})
        self.assertTrue(len(mentor["provider_label"]) > 0)

    def test_custom_task_creation_and_user_isolation(self) -> None:
        res_create = self.client.post(
            "/dashboard/tasks",
            json={
                "title": "Practice Binary Search on Answer",
                "category": "DSA",
                "topic": "Binary Search",
                "estimated_minutes": 35,
                "platform": "LeetCode",
                "resource_url": "https://leetcode.com/problems/koko-eating-bananas/",
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_create.status_code, 201, res_create.text)
        task_id = res_create.json()["id"]

        # User B must NOT be able to mutate User A's task
        res_forbidden = self.client.patch(
            f"/dashboard/tasks/{task_id}/action",
            json={"action": "complete"},
            headers=self.headers_b,
        )
        self.assertEqual(res_forbidden.status_code, 404)

        # Verify task in DB is still untouched
        task_in_db = self.db.scalar(select(DailyTask).where(DailyTask.id == task_id))
        self.assertIsNotNone(task_in_db)
        self.assertFalse(task_in_db.completed)

    def test_different_goals_skills_and_time_generate_distinct_plans_within_budget(self) -> None:
        # Student A: Frontend Developer, Beginner, 45 min/day
        res_a = self.client.post(
            "/onboarding/complete",
            json={
                "target_role": "Frontend Developer",
                "daily_study_minutes": 45,
                "enabled_tracks": ["dsa", "ai_tech", "development", "aptitude"],
                "skill_assessment": {
                    "programming_languages": ["JavaScript"],
                    "dsa_level": "Beginner",
                    "development_level": "Beginner",
                    "ai_tech_level": "Beginner",
                    "aptitude_level": "Beginner",
                    "communication_level": "Beginner",
                },
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_a.status_code, 200, res_a.text)

        # Student B: Data Analyst, Advanced, 120 min/day
        res_b = self.client.post(
            "/onboarding/complete",
            json={
                "target_role": "Data Analyst",
                "daily_study_minutes": 120,
                "enabled_tracks": ["dsa", "ai_tech", "development", "aptitude"],
                "skill_assessment": {
                    "programming_languages": ["Python", "SQL"],
                    "dsa_level": "Advanced",
                    "development_level": "Advanced",
                    "ai_tech_level": "Intermediate",
                    "aptitude_level": "Advanced",
                    "communication_level": "Advanced",
                },
            },
            headers=self.headers_b,
        )
        self.assertEqual(res_b.status_code, 200, res_b.text)

        today_a = self.client.get("/dashboard/today", headers=self.headers_a).json()
        today_b = self.client.get("/dashboard/today", headers=self.headers_b).json()

        # Strict daily study budget enforcement (never exceed available minutes)
        self.assertLessEqual(today_a["total_planned_minutes"], 45)
        self.assertGreater(today_a["total_planned_minutes"], 0)
        self.assertLessEqual(today_b["total_planned_minutes"], 120)
        self.assertGreater(today_b["total_planned_minutes"], today_a["total_planned_minutes"])

        # Meaningfully different task sets for Frontend Beginner vs Data Analyst Advanced
        keys_a = {t["source_catalog_key"] for t in today_a["tasks"]}
        keys_b = {t["source_catalog_key"] for t in today_b["tasks"]}
        self.assertNotEqual(keys_a, keys_b)
        self.assertTrue(
            any(k in keys_a for k in ("tech-react-learn", "dev-css-grid")),
            f"Expected frontend-tailored resource in {keys_a}",
        )
        self.assertTrue(
            any(k in keys_b for k in ("tech-sql-window", "tech-pandas-intro", "tech-postgres-sql")),
            f"Expected data-analyst resource in {keys_b}",
        )

    def test_refresh_plan_never_repeats_completed_tasks(self) -> None:
        # Seed a catalog task completed 5 days ago
        past_done = DailyTask(
            user_id=self.user_a.id,
            title="Two Sum",
            due_date=date.today() - timedelta(days=5),
            completed=True,
            status="completed",
            category="DSA – Arrays & Hashing",
            track_slug="dsa",
            topic="Arrays",
            difficulty="Easy",
            estimated_minutes=20,
            platform="LeetCode",
            resource_url="https://leetcode.com/problems/two-sum/",
            source_catalog_key="dsa-two-sum",
            ai_generated=True,
        )
        self.db.add(past_done)
        self.db.commit()

        # Generate today's plan & complete the first task
        plan_1 = self.client.post("/dashboard/today/generate", headers=self.headers_a).json()
        keys_1 = [t["source_catalog_key"] for t in plan_1["tasks"]]
        self.assertNotIn("dsa-two-sum", keys_1)

        completed_task = plan_1["tasks"][0]
        self.client.patch(
            f"/dashboard/tasks/{completed_task['id']}/action",
            json={"action": "complete"},
            headers=self.headers_a,
        )

        # Refresh today's plan -> completed task must remain once (completed) and never be duplicated
        plan_2 = self.client.post("/dashboard/today/generate", headers=self.headers_a).json()
        matching = [
            t for t in plan_2["tasks"] if t["source_catalog_key"] == completed_task["source_catalog_key"]
        ]
        self.assertEqual(len(matching), 1)
        self.assertTrue(matching[0]["completed"])
        self.assertNotIn("dsa-two-sum", [t["source_catalog_key"] for t in plan_2["tasks"]])
        self.assertLessEqual(plan_2["total_planned_minutes"], plan_2["daily_study_minutes"])

    def test_all_catalog_external_links_are_specific_deep_resources(self) -> None:
        for item in RESOURCE_CATALOG:
            if item.resource_url is None:
                continue
            parsed = urlparse(item.resource_url)
            self.assertEqual(parsed.scheme, "https", f"{item.key} must use HTTPS")
            self.assertTrue(bool(parsed.netloc), f"{item.key} must have a valid domain")
            self.assertNotIn(
                parsed.path.strip(),
                ("", "/"),
                f"{item.key} ({item.resource_url}) must link to a specific resource, not a homepage",
            )

