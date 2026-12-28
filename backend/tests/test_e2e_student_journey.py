"""Phase 7 End-to-End 27-Step Student Journey & Data-Consistency Regression Suite.

Exercises the complete connected PlacementPath 2.0 workflow on an isolated
transactional PostgreSQL savepoint (zero pollution of real student records).
"""

from datetime import date, datetime, timedelta, timezone
from io import BytesIO
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.rate_limiter import rate_limiter
from app.database import SessionLocal, engine, get_db
from app.main import app


class TestPhase7EndToEndStudentJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.connection = engine.connect()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.connection.close()

    def setUp(self) -> None:
        rate_limiter._events.clear()
        self.transaction = self.connection.begin()
        self.db = SessionLocal(bind=self.connection, join_transaction_mode="create_savepoint")
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)
        self._env_patch = patch.dict(
            os.environ,
            {"AI_PROVIDER": "fallback", "GEMINI_API_KEY": "", "OPENAI_API_KEY": ""},
            clear=False,
        )
        self._env_patch.start()

    def tearDown(self) -> None:
        self._env_patch.stop()
        app.dependency_overrides.clear()
        self.db.close()
        self.transaction.rollback()

    def test_complete_27_step_student_journey_and_data_consistency(self) -> None:
        email = "phase7.e2e.student@example.com"
        password = "E2eStrongPassword!2027"

        # 1. Student registration (public endpoint) & verify /college/* is absent (404)
        self.assertEqual(self.client.get("/college/admin/overview").status_code, 404)
        reg = self.client.post(
            "/auth/register",
            json={"name": "Ananya E2E", "email": email, "password": password},
        )
        self.assertEqual(reg.status_code, 201, reg.text)

        # 2. Login
        login = self.client.post("/auth/login", json={"email": email, "password": password})
        self.assertEqual(login.status_code, 200, login.text)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 3–6. 5-step onboarding: academic, career goal, skills, study time (90 min), enabled tracks (disable aptitude)
        onb = self.client.post(
            "/onboarding/complete",
            headers=headers,
            json={
                "college": "National Tech University",
                "degree": "B.Tech",
                "branch": "Computer Science",
                "graduation_year": 2027,
                "current_academic_year": "3rd Year",
                "cgpa": 8.75,
                "target_role": "Backend Developer",
                "target_placement_date": (date.today() + timedelta(days=150)).isoformat(),
                "opportunity_preference": "Internship",
                "skill_assessment": {
                    "programming_languages": ["Python", "SQL"],
                    "dsa_level": "Intermediate",
                    "development_level": "Intermediate",
                    "ai_tech_level": "Beginner",
                    "aptitude_level": "Beginner",
                    "communication_level": "Intermediate",
                },
                "daily_study_minutes": 90,
                "enabled_tracks": ["dsa", "development", "core_cs", "communication"],
            },
        )
        self.assertEqual(onb.status_code, 200, onb.text)
        self.assertTrue(onb.json()["onboarding_completed"])

        # 7. Personalized Dashboard respects 90-min cap & excludes disabled 'aptitude' track
        dash1 = self.client.get("/dashboard/today", headers=headers)
        self.assertEqual(dash1.status_code, 200, dash1.text)
        d1 = dash1.json()
        self.assertLessEqual(d1["total_planned_minutes"], 90)
        for task in d1["tasks"]:
            self.assertNotEqual(task["track_slug"], "aptitude")
            if task["resource_url"]:
                self.assertTrue(task["resource_url"].startswith("https://"))

        # Complete first daily task & confirm regeneration preserves completed tasks
        first_task = d1["tasks"][0]
        done_res = self.client.patch(
            f"/dashboard/tasks/{first_task['id']}/action",
            headers=headers,
            json={"action": "complete"},
        )
        self.assertEqual(done_res.status_code, 200, done_res.text)

        # 8–12. Open resource (mark concept complete), record assisted attempt -> spaced rep (+3d),
        #       then independent reattempt -> spaced rep (+7d) with ZERO duplicate unique solve count!
        prep_ov = self.client.get("/preparation/overview", headers=headers)
        self.assertEqual(prep_ov.status_code, 200, prep_ov.text)
        dsa_track = self.client.get("/preparation/tracks/dsa", headers=headers)
        self.assertEqual(dsa_track.status_code, 200, dsa_track.text)
        h_data = next(t for t in dsa_track.json()["topics"] if t["slug"] == "dsa-hashing")
        first_res_key = h_data["resources"][0]["key"]
        first_prob_key = h_data["problems"][0]["problem_key"]

        res_mark = self.client.post(
            "/preparation/resources/toggle",
            headers=headers,
            json={
                "track_slug": "dsa",
                "topic_slug": "dsa-hashing",
                "resource_key": first_res_key,
                "completed": True,
            },
        )
        self.assertEqual(res_mark.status_code, 200, res_mark.text)

        att_assisted = self.client.post(
            "/preparation/attempts",
            headers=headers,
            json={
                "problem_key": first_prob_key,
                "attempt_status": "solved_with_hints",
                "time_spent_minutes": 25,
                "assistance_required": "hints",
                "personal_difficulty": 3,
                "approach_used": "Frequency map",
            },
        )
        self.assertEqual(att_assisted.status_code, 201, att_assisted.text)
        self.assertTrue(att_assisted.json()["unique_solved_incremented"])

        att_indep = self.client.post(
            "/preparation/attempts",
            headers=headers,
            json={
                "problem_key": first_prob_key,
                "attempt_status": "solved_independently",
                "time_spent_minutes": 18,
                "assistance_required": "none",
                "personal_difficulty": 2,
                "approach_used": "O(n) HashMap",
            },
        )
        self.assertEqual(att_indep.status_code, 201, att_indep.text)
        self.assertFalse(att_indep.json()["unique_solved_incremented"])

        prog = self.client.get("/progress/unified", headers=headers).json()
        self.assertEqual(prog["unique_coding_problems_solved"], 1)
        self.assertEqual(prog["independently_solved_count"], 1)
        self.assertEqual(prog["assisted_solutions_count"], 0)

        # 13–14. Development milestone completion + Communication practice logging
        ms_res = self.client.post(
            "/preparation/development/milestones",
            headers=headers,
            json={
                "topic_slug": "dev-backend",
                "project_name": "E2E Microservice",
                "milestone_title": "Shipped JWT auth & PostgreSQL tests",
                "repository_url": "https://github.com/ananya/e2e-service",
                "status": "completed",
            },
        )
        self.assertEqual(ms_res.status_code, 201, ms_res.text)
        ms_id = ms_res.json()["id"]

        comm_res = self.client.post(
            "/preparation/communication/sessions",
            headers=headers,
            json={
                "topic_slug": "comm-jam",
                "prompt_title": "Explain REST API idempotency in 60s",
                "duration_minutes": 10,
                "confidence_rating": 4,
                "improvement_notes": "Kept structure tight with concrete PUT vs POST example.",
            },
        )
        self.assertEqual(comm_res.status_code, 201, comm_res.text)

        # 15–17. AI Mentor chat, intelligent daily plan regen preserving completed tasks, weekly review
        chat = self.client.post(
            "/mentor/chat",
            headers=headers,
            json={"message": "What should I study today?"},
        )
        self.assertEqual(chat.status_code, 200, chat.text)
        self.assertEqual(chat.json()["engine_source"], "deterministic_fallback")

        plan_regen = self.client.post(
            "/mentor/daily-plan",
            headers=headers,
            json={"available_minutes": 90, "study_mode": "standard", "apply_to_dashboard": True},
        )
        self.assertEqual(plan_regen.status_code, 200, plan_regen.text)
        self.assertGreaterEqual(plan_regen.json()["preserved_completed_count"], 1)
        self.assertLessEqual(plan_regen.json()["total_planned_minutes"], 90)

        weekly = self.client.get("/mentor/weekly-review", headers=headers)
        self.assertEqual(weekly.status_code, 200, weekly.text)
        self.assertEqual(weekly.json()["unique_problems_solved_total"], 1)

        # 18–21. Import dev milestone to Portfolio, create Resume Builder version, add project with confirmation, export PDF, run JD match
        imp_proj = self.client.post(f"/career/projects/import-milestone/{ms_id}", headers=headers)
        self.assertEqual(imp_proj.status_code, 201, imp_proj.text)
        proj_id = imp_proj.json()["id"]

        rv = self.client.post(
            "/career/resumes",
            headers=headers,
            json={"version_name": "Backend Intern E2E", "template_key": "modern_clean", "seed_from_profile": True},
        )
        self.assertEqual(rv.status_code, 201, rv.text)
        rv_id = rv.json()["id"]

        add_proj = self.client.post(
            f"/career/projects/{proj_id}/add-to-resume",
            headers=headers,
            json={"resume_version_id": rv_id, "confirm": True},
        )
        self.assertEqual(add_proj.status_code, 200, add_proj.text)

        pdf = self.client.get(f"/career/resumes/{rv_id}/export-pdf", headers=headers)
        self.assertEqual(pdf.status_code, 200)
        pdf_text = "\n".join(p.extract_text() or "" for p in PdfReader(BytesIO(pdf.content)).pages)
        self.assertIn("Ananya E2E", pdf_text)
        self.assertIn("E2E Microservice", pdf_text)

        jd_match = self.client.post(
            "/career/jd-match",
            headers=headers,
            json={
                "job_title": "Backend Intern",
                "resume_version_id": rv_id,
                "job_description": "Seeking Backend Developer Intern with Python, SQL, FastAPI, Docker and REST APIs.",
            },
        )
        self.assertEqual(jd_match.status_code, 200, jd_match.text)
        self.assertIn("Python", jd_match.json()["matched_skills"])

        # 22. Interview Studio written attempt
        iv = self.client.post(
            "/career/interview-studio/attempt",
            headers=headers,
            json={
                "question_key": "swdev-rest-api-idempotency-status",
                "written_answer": "GET, PUT and DELETE are idempotent unlike POST. I return 201, 404, 409, and 422 status codes with Pydantic schema validation and pagination.",
                "confidence_level": 4,
                "needs_reattempt": False,
            },
        )
        self.assertEqual(iv.status_code, 201, iv.text)

        # 23–24. Manual Opportunity import -> Application tracking -> Company Prep -> Dashboard Career Pulse
        opp = self.client.post(
            "/jobs/import",
            headers=headers,
            json={
                "title": "Backend Intern 2027",
                "company_name": "CloudScale India",
                "location": "Hyderabad, India",
                "opportunity_type": "Internship",
                "experience_level": "Internship",
                "work_mode": "Hybrid",
                "required_skills": ["Python", "SQL", "Docker"],
                "apply_url": "https://careers.cloudscale.example/backend-intern",
                "source_name": "Official Company Portal",
            },
        )
        self.assertEqual(opp.status_code, 201, opp.text)

        app_rec = self.client.post(
            "/applications",
            headers=headers,
            json={
                "company_name": "CloudScale India",
                "job_role": "Backend Intern 2027",
                "application_date": date.today().isoformat(),
                "deadline": (date.today() + timedelta(days=7)).isoformat(),
                "status": "Interview scheduled",
                "interview_date": (datetime.now(timezone.utc) + timedelta(days=4)).isoformat(),
                "resume_version_used": "Backend Intern E2E",
            },
        )
        self.assertEqual(app_rec.status_code, 201, app_rec.text)

        # 25. Placement Readiness reflects real multi-module activity
        ready = self.client.get("/readiness/overview", headers=headers)
        self.assertEqual(ready.status_code, 200, ready.text)
        self.assertGreater(ready.json()["overall_score"], 0)

        # 26–27. Re-login persistence + Account & Settings preferences update
        relogin = self.client.post("/auth/login", json={"email": email, "password": password})
        self.assertEqual(relogin.status_code, 200)
        headers2 = {"Authorization": f"Bearer {relogin.json()['access_token']}"}

        dash2 = self.client.get("/dashboard/today", headers=headers2).json()
        self.assertTrue(
            any(d["company_name"] == "CloudScale India" for d in dash2["career_pulse"]["upcoming_deadlines"])
        )
        self.assertTrue(
            any(i["company_name"] == "CloudScale India" for i in dash2["career_pulse"]["scheduled_interviews"])
        )

        settings_upd = self.client.put(
            "/settings/preferences",
            headers=headers2,
            json={"daily_dsa_goal": 3, "weekly_summary": True},
        )
        self.assertEqual(settings_upd.status_code, 200, settings_upd.text)
        self.assertEqual(settings_upd.json()["daily_dsa_goal"], 3)


if __name__ == "__main__":
    unittest.main()
