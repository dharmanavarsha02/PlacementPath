from datetime import date, datetime, timedelta, timezone
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.application import Application
from app.models.coding_profile import CodingProfile
from app.models.dsa_completion import DSACompletion
from app.models.dsa_problem import DSAProblem
from app.models.dsa_target import DSATarget
from app.models.interview_progress import InterviewProgress
from app.models.job_opportunity import JobOpportunity, SavedOpportunity
from app.models.mock_interview import MockInterviewAnswer, MockInterviewSession
from app.models.portfolio import Certification, Portfolio, Project
from app.models.readiness_snapshot import ReadinessSnapshot
from app.models.resume_analysis import ResumeAnalysis
from app.models.skill import Skill
from app.models.user import User


class TestPlacementReadinessAPI(unittest.TestCase):
    """Transactional integration tests for Phase 7 Placement Readiness Dashboard."""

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
            name="Readiness Student A",
            email="test_ready_a@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Backend Developer",
        )
        self.user_b = User(
            name="Readiness Student B",
            email="test_ready_b@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Software Developer",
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
        self.assertIn(self.client.get("/readiness/overview").status_code, (401, 403))
        self.assertIn(self.client.post("/readiness/snapshot").status_code, (401, 403))

    def test_empty_student_readiness_is_zero_and_transparent(self) -> None:
        res = self.client.get("/readiness/overview", headers=self.headers_a)
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()

        self.assertEqual(body["overall_score"], 0)
        self.assertEqual(body["readiness_band"], "Getting Started")
        self.assertEqual(len(body["pillars"]), 7)
        self.assertEqual(sum(p["weight_percent"] for p in body["pillars"]), 100)
        self.assertIn("does not predict", body["disclaimer"].lower())
        self.assertGreaterEqual(len(body["recommendations"]), 4)
        self.assertEqual(len(body["history"]), 1)

    def test_weighted_readiness_from_real_multi_module_data(self) -> None:
        now = datetime.now(timezone.utc)

        # 1. DSA Problems + Completions + Targets
        self.db.add(
            DSATarget(
                user_id=self.user_a.id,
                daily_target=1,
                weekly_target=4,
                monthly_target=15,
                total_target=10,
            )
        )
        topics = ["Arrays", "Strings", "Hashing", "Trees", "Graphs", "Dynamic Programming"]
        for idx, topic in enumerate(topics):
            prob = DSAProblem(
                user_id=self.user_a.id,
                title=f"Sample Problem {idx + 1}",
                topic=topic,
                difficulty="Medium" if idx % 2 == 0 else "Easy",
                status="Solved",
            )
            self.db.add(prob)
            self.db.flush()
            self.db.add(
                DSACompletion(
                    user_id=self.user_a.id,
                    problem_id=prob.id,
                    completed_at=now - timedelta(days=idx),
                )
            )

        # 2. Skills
        self.db.add_all([
            Skill(user_id=self.user_a.id, skill_name="Python", proficiency=85, status="Completed"),
            Skill(user_id=self.user_a.id, skill_name="SQL & PostgreSQL", proficiency=80, status="Completed"),
            Skill(user_id=self.user_a.id, skill_name="REST APIs & Backend", proficiency=75, status="Completed"),
            Skill(user_id=self.user_a.id, skill_name="Git & GitHub", proficiency=80, status="Completed"),
        ])

        # 3. Mock Interviews + Study Question Bank
        for s_idx in range(2):
            sess = MockInterviewSession(
                user_id=self.user_a.id,
                target_role="Backend Developer",
                category="Mixed",
                difficulty="Intermediate",
                status="completed",
                total_questions=1,
                answered_questions=1,
                average_score=84,
                started_at=now - timedelta(days=s_idx + 1),
                completed_at=now - timedelta(days=s_idx + 1),
            )
            self.db.add(sess)
            self.db.flush()
            self.db.add(
                MockInterviewAnswer(
                    session_id=sess.id,
                    user_id=self.user_a.id,
                    question_order=1,
                    question_key=f"q-{s_idx}",
                    category="DSA",
                    difficulty="Intermediate",
                    question_text="Explain hash tables.",
                    expected_concepts=["hashing"],
                    reference_answer="Model answer.",
                    user_answer="Detailed answer with complexity.",
                    score=84,
                    concept_coverage_score=85,
                    clarity_structure_score=82,
                    depth_examples_score=84,
                    matched_concepts=["hashing"],
                    missed_concepts=[],
                    feedback="Solid.",
                    improvement_tips=[],
                    answered_at=now,
                )
            )

        for q_idx in range(6):
            self.db.add(
                InterviewProgress(
                    user_id=self.user_a.id,
                    question_id=f"study-q-{q_idx}",
                )
            )

        # 4. Portfolio + Resume Analysis + Projects + Certifications + Coding Profile
        self.db.add(
            Portfolio(
                user_id=self.user_a.id,
                github="https://github.com/studenta",
                linkedin="https://linkedin.com/in/studenta",
                resume_name="resume_v2.pdf",
                resume_path="1_abc.pdf",
            )
        )
        self.db.add(
            ResumeAnalysis(
                user_id=self.user_a.id,
                version_number=1,
                resume_name="resume_v2.pdf",
                resume_sha256="b" * 64,
                page_count=1,
                word_count=410,
                target_role="Backend Developer",
                overall_score=82,
                skill_match_score=80,
                keyword_match_score=78,
                structure_score=90,
                impact_score=82,
                extracted_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
                sections_detected={"education": True, "projects": True},
                matched_skills=["Python", "FastAPI"],
                missing_skills=["Kubernetes"],
                matched_keywords=["backend"],
                missing_keywords=[],
                suggestions=[],
                learning_recommendations=[],
            )
        )
        self.db.add_all([
            Project(user_id=self.user_a.id, name="PlacementPath", detail="Full stack platform"),
            Project(user_id=self.user_a.id, name="TaskQueue", detail="Async worker queue"),
            Certification(user_id=self.user_a.id, name="AWS Cloud Practitioner", issuer="AWS"),
            CodingProfile(
                user_id=self.user_a.id,
                platform="leetcode",
                username="studenta_lc",
                total_solved=50,
                easy_solved=20,
                medium_solved=25,
                hard_solved=5,
            ),
        ])

        # 5. Applications + Saved Opportunity
        self.db.add_all([
            Application(
                user_id=self.user_a.id,
                company_name="Razorpay",
                job_role="Backend Intern",
                application_date=date.today(),
                status="Interview",
            ),
            Application(
                user_id=self.user_a.id,
                company_name="Atlassian",
                job_role="SDE Intern",
                application_date=date.today(),
                status="Applied",
            ),
        ])
        opp = JobOpportunity(
            owner_user_id=self.user_a.id,
            dedup_hash="c" * 64,
            title="SDE Intern",
            company_name="TechCo India",
            location="Bengaluru, India",
            apply_url="https://techco.example.com/intern",
            source_name="Manual",
        )
        self.db.add(opp)
        self.db.flush()
        self.db.add(SavedOpportunity(user_id=self.user_a.id, opportunity_id=opp.id))
        self.db.commit()

        res = self.client.get("/readiness/overview", headers=self.headers_a)
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()

        self.assertGreaterEqual(body["overall_score"], 60)
        self.assertIn(
            body["readiness_band"],
            ("Interview-Capable", "Placement-Ready Momentum"),
        )
        for p in body["pillars"]:
            self.assertGreater(p["score"], 0, f"Pillar {p['key']} should be > 0")

        expected_overall = round(
            sum(p["score"] * (p["weight_percent"] / 100.0) for p in body["pillars"])
        )
        self.assertEqual(body["overall_score"], expected_overall)

        # Role preview query parameter works without modifying saved target_role
        preview = self.client.get(
            "/readiness/overview?role=Data+Analyst", headers=self.headers_a
        )
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json()["target_role"], "Data Analyst")

    def test_snapshot_upsert_history_delta_and_user_isolation(self) -> None:
        yesterday = date.today() - timedelta(days=1)
        self.db.add(
            ReadinessSnapshot(
                user_id=self.user_a.id,
                snapshot_date=yesterday,
                target_role="Backend Developer",
                overall_score=40,
                readiness_band="Building Foundation",
                pillar_scores={"dsa": 40},
            )
        )
        self.db.commit()

        # Call snapshot endpoint twice today -> must upsert cleanly without IntegrityError
        snap1 = self.client.post("/readiness/snapshot", headers=self.headers_a)
        snap2 = self.client.post("/readiness/snapshot", headers=self.headers_a)
        self.assertEqual(snap1.status_code, 201, snap1.text)
        self.assertEqual(snap2.status_code, 201, snap2.text)

        snaps_a = list(
            self.db.scalars(
                select(ReadinessSnapshot).where(ReadinessSnapshot.user_id == self.user_a.id)
            ).all()
        )
        self.assertEqual(len(snaps_a), 2)

        overview_a = self.client.get("/readiness/overview", headers=self.headers_a).json()
        self.assertEqual(len(overview_a["history"]), 2)
        self.assertEqual(overview_a["score_delta"], overview_a["overall_score"] - 40)

        # User B must NOT see User A's snapshots
        overview_b = self.client.get("/readiness/overview", headers=self.headers_b).json()
        self.assertEqual(len(overview_b["history"]), 1)
        self.assertIsNone(overview_b["score_delta"])


if __name__ == "__main__":
    unittest.main()
