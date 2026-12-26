from datetime import date, datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limiter import rate_limiter
from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.application import Application
from app.models.resume_analysis import ResumeAnalysis
from app.models.roadmap_task import RoadmapTask
from app.models.skill import Skill
from app.models.user import User
from app.services.job_provider_service import NormalizedJobListing


class _FakeFeedProvider:
    id = "fake_public_feed"
    name = "Fake Public Feed"
    attribution_url = "https://example.com/jobs-api"

    def fetch_listings(self, limit: int = 15) -> list[NormalizedJobListing]:
        now = datetime.now(timezone.utc)
        item = NormalizedJobListing(
            title="Junior Backend Engineer (Remote)",
            company_name="OpenStack India Labs",
            location="Bengaluru, India",
            country="India",
            opportunity_type="Full-Time",
            experience_level="Entry-Level (0-2 yrs)",
            work_mode="Remote",
            compensation_text="INR 10-12 LPA",
            required_skills=["Python", "FastAPI", "PostgreSQL"],
            description="Entry-level backend engineering opportunity building APIs.",
            apply_url="https://example.com/careers/junior-backend-unique-phase6",
            source_name="Fake Public Feed",
            source_url="https://example.com/jobs-api",
            external_id="fake-101",
            posted_at=now,
        )
        # Return duplicate inside the same batch to verify deduplication
        return [item, item]


class TestJobDiscoveryAPI(unittest.TestCase):
    """Transactional integration tests for Phase 6 Job & Internship Discovery."""

    def setUp(self) -> None:
        assert engine is not None, "DATABASE_URL must be configured."
        rate_limiter.reset()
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
            name="Job Seeker A",
            email="test_jobs_a@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Backend Developer",
        )
        self.user_b = User(
            name="Job Seeker B",
            email="test_jobs_b@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Frontend Developer",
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
        rate_limiter.reset()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()

    @classmethod
    def tearDownClass(cls) -> None:
        if engine is not None:
            engine.dispose()

    def test_requires_authentication(self) -> None:
        self.assertIn(self.client.get("/jobs/discover").status_code, (401, 403))
        self.assertIn(self.client.post("/jobs/sync").status_code, (401, 403))
        self.assertIn(self.client.post("/jobs/import", json={}).status_code, (401, 403))

    def test_manual_import_duplicate_detection_and_user_isolation(self) -> None:
        payload = {
            "title": "Software Engineer Intern (Backend)",
            "company_name": "Acme India Tech",
            "location": "Bengaluru, India",
            "country": "India",
            "opportunity_type": "Internship",
            "experience_level": "Internship",
            "work_mode": "Hybrid",
            "compensation_text": "₹40,000/month",
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "description": "Summer internship for final-year B.Tech CS students.",
            "apply_url": "https://careers.acme-india.example.com/intern-2026",
            "application_deadline": (date.today() + timedelta(days=12)).isoformat(),
            "source_name": "Official Company Careers",
        }

        created = self.client.post("/jobs/import", json=payload, headers=self.headers_a)
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        self.assertTrue(body["is_manual_import"])
        self.assertFalse(body["is_expired"])
        self.assertEqual(body["days_until_deadline"], 12)
        opp_id = body["id"]

        # Duplicate manual import must return 409 Conflict
        dup = self.client.post("/jobs/import", json=payload, headers=self.headers_a)
        self.assertEqual(dup.status_code, 409)

        # User B must NOT see User A's private manual import or delete it
        disc_b = self.client.get("/jobs/discover", headers=self.headers_b)
        self.assertEqual(disc_b.status_code, 200)
        b_ids = [o["id"] for o in disc_b.json()["opportunities"]]
        self.assertNotIn(opp_id, b_ids)

        del_b = self.client.delete(f"/jobs/{opp_id}", headers=self.headers_b)
        self.assertEqual(del_b.status_code, 404)

        # User A can delete their own manual import
        del_a = self.client.delete(f"/jobs/{opp_id}", headers=self.headers_a)
        self.assertEqual(del_a.status_code, 204)

    def test_resume_and_skills_compatibility_scoring(self) -> None:
        # Seed Skills Tracker + latest ResumeAnalysis for User A
        self.db.add_all([
            Skill(user_id=self.user_a.id, skill_name="Python", proficiency=80, status="Completed"),
            Skill(user_id=self.user_a.id, skill_name="SQL", proficiency=70, status="Learning"),
        ])
        self.db.add(
            ResumeAnalysis(
                user_id=self.user_a.id,
                version_number=1,
                resume_name="student_resume.pdf",
                resume_sha256="a" * 64,
                page_count=1,
                word_count=320,
                target_role="Backend Developer",
                overall_score=78,
                skill_match_score=75,
                keyword_match_score=72,
                structure_score=88,
                impact_score=75,
                extracted_skills=["FastAPI", "Docker", "Git"],
                sections_detected={"education": True, "projects": True},
                matched_skills=["FastAPI", "Docker"],
                missing_skills=["Kubernetes"],
                matched_keywords=["api", "backend"],
                missing_keywords=["kubernetes"],
                suggestions=[],
                learning_recommendations=[],
            )
        )
        self.db.commit()

        imported = self.client.post(
            "/jobs/import",
            json={
                "title": "Backend Developer Intern",
                "company_name": "CloudScale Bengaluru",
                "location": "Bengaluru, India",
                "country": "India",
                "opportunity_type": "Internship",
                "experience_level": "Internship",
                "work_mode": "Hybrid",
                "required_skills": ["Python", "FastAPI", "Docker", "Kubernetes"],
                "apply_url": "https://cloudscale.example.com/jobs/backend-intern",
            },
            headers=self.headers_a,
        )
        self.assertEqual(imported.status_code, 201, imported.text)
        opp_id = imported.json()["id"]

        disc = self.client.get("/jobs/discover", headers=self.headers_a)
        self.assertEqual(disc.status_code, 200)
        data = disc.json()
        self.assertTrue(data["resume_skills_used"])
        self.assertGreaterEqual(data["student_skills_count"], 5)

        target = next(o for o in data["opportunities"] if o["id"] == opp_id)
        self.assertEqual(set(target["matched_skills"]), {"Python", "FastAPI", "Docker"})
        self.assertEqual(target["missing_skills"], ["Kubernetes"])
        self.assertEqual(target["compatibility_breakdown"]["skill_score"], 75)
        self.assertEqual(target["compatibility_breakdown"]["role_score"], 100)
        self.assertEqual(target["compatibility_breakdown"]["eligibility_score"], 100)
        # 0.60*75 + 0.25*100 + 0.15*100 = 45 + 25 + 15 = 85
        self.assertEqual(target["compatibility_score"], 85)

    def test_expired_filtering_and_multi_filters(self) -> None:
        active_res = self.client.post(
            "/jobs/import",
            json={
                "title": "SDE Fresher - Hyderabad",
                "company_name": "FinTech India",
                "location": "Hyderabad, India",
                "country": "India",
                "opportunity_type": "Full-Time",
                "experience_level": "Fresher",
                "work_mode": "On-site",
                "compensation_text": "₹14 LPA",
                "required_skills": ["Java", "Spring Boot", "SQL"],
                "apply_url": "https://fintech.example.com/sde-fresher",
                "application_deadline": (date.today() + timedelta(days=10)).isoformat(),
            },
            headers=self.headers_a,
        )
        expired_res = self.client.post(
            "/jobs/import",
            json={
                "title": "Expired Intern Drive",
                "company_name": "OldDrive Corp",
                "location": "Mumbai, India",
                "country": "India",
                "opportunity_type": "Internship",
                "experience_level": "Internship",
                "work_mode": "Remote",
                "required_skills": ["React"],
                "apply_url": "https://olddrive.example.com/expired",
                "application_deadline": (date.today() - timedelta(days=3)).isoformat(),
            },
            headers=self.headers_a,
        )
        self.assertEqual(active_res.status_code, 201)
        self.assertEqual(expired_res.status_code, 201)
        active_id = active_res.json()["id"]
        expired_id = expired_res.json()["id"]

        # Default hides expired
        default_disc = self.client.get("/jobs/discover", headers=self.headers_a).json()
        default_ids = [o["id"] for o in default_disc["opportunities"]]
        self.assertIn(active_id, default_ids)
        self.assertNotIn(expired_id, default_ids)
        self.assertGreaterEqual(default_disc["expired_hidden_count"], 1)

        # include_expired=true surfaces expired listing
        with_exp = self.client.get(
            "/jobs/discover?include_expired=true", headers=self.headers_a
        ).json()
        exp_item = next(o for o in with_exp["opportunities"] if o["id"] == expired_id)
        self.assertTrue(exp_item["is_expired"])

        # Multi-filter check
        filtered = self.client.get(
            "/jobs/discover?location=Hyderabad&work_mode=On-site&has_compensation=true&skill=Spring",
            headers=self.headers_a,
        ).json()
        filtered_ids = [o["id"] for o in filtered["opportunities"]]
        self.assertIn(active_id, filtered_ids)

    def test_save_track_application_and_skills_roadmap_integrations(self) -> None:
        imported = self.client.post(
            "/jobs/import",
            json={
                "title": "Platform Intern",
                "company_name": "PayGrid India",
                "location": "Pune, India",
                "country": "India",
                "opportunity_type": "Internship",
                "experience_level": "Internship",
                "work_mode": "Hybrid",
                "compensation_text": "₹35,000/month",
                "required_skills": ["GraphQL", "Docker"],
                "apply_url": "https://paygrid.example.com/platform-intern",
                "application_deadline": (date.today() + timedelta(days=7)).isoformat(),
            },
            headers=self.headers_a,
        )
        self.assertEqual(imported.status_code, 201)
        opp_id = imported.json()["id"]

        # Save & filter saved_only
        save_res = self.client.post(f"/jobs/{opp_id}/save", headers=self.headers_a)
        self.assertEqual(save_res.status_code, 201)
        self.assertTrue(save_res.json()["saved"])

        saved_only = self.client.get(
            "/jobs/discover?saved_only=true", headers=self.headers_a
        ).json()
        self.assertEqual([o["id"] for o in saved_only["opportunities"]], [opp_id])

        # Track in Applications (idempotent)
        track1 = self.client.post(
            f"/jobs/{opp_id}/track-application", headers=self.headers_a
        )
        self.assertEqual(track1.status_code, 201)
        self.assertFalse(track1.json()["already_tracked"])
        app_id = track1.json()["application_id"]

        db_app = self.db.scalar(select(Application).where(Application.id == app_id))
        self.assertIsNotNone(db_app)
        self.assertEqual(db_app.company_name, "PayGrid India")
        self.assertEqual(db_app.job_role, "Platform Intern")

        track2 = self.client.post(
            f"/jobs/{opp_id}/track-application", headers=self.headers_a
        )
        self.assertEqual(track2.status_code, 201)
        self.assertTrue(track2.json()["already_tracked"])
        self.assertEqual(track2.json()["application_id"], app_id)

        # Add missing skill & learning roadmap task (deduplicated)
        sk1 = self.client.post(
            "/jobs/apply-skill", json={"skill_name": "GraphQL"}, headers=self.headers_a
        )
        sk2 = self.client.post(
            "/jobs/apply-skill", json={"skill_name": "GraphQL"}, headers=self.headers_a
        )
        self.assertTrue(sk1.json()["created"])
        self.assertFalse(sk2.json()["created"])

        rm1 = self.client.post(
            "/jobs/apply-roadmap-task",
            json={
                "title": "Build fundamentals in GraphQL",
                "description": "From PayGrid India listing",
                "week_number": 1,
            },
            headers=self.headers_a,
        )
        rm2 = self.client.post(
            "/jobs/apply-roadmap-task",
            json={
                "title": "Build fundamentals in GraphQL",
                "description": "From PayGrid India listing",
                "week_number": 1,
            },
            headers=self.headers_a,
        )
        self.assertTrue(rm1.json()["created"])
        self.assertFalse(rm2.json()["created"])
        self.assertIsNotNone(
            self.db.scalar(
                select(RoadmapTask).where(
                    RoadmapTask.user_id == self.user_a.id,
                    RoadmapTask.title == "Build fundamentals in GraphQL",
                )
            )
        )

        # Unsave works cleanly
        unsave = self.client.delete(f"/jobs/{opp_id}/save", headers=self.headers_a)
        self.assertEqual(unsave.status_code, 200)
        self.assertFalse(unsave.json()["saved"])

    def test_public_feed_sync_dedup_and_delete_protection(self) -> None:
        with patch(
            "app.services.job_discovery_service.get_enabled_feed_providers",
            return_value=[_FakeFeedProvider()],
        ):
            sync_res = self.client.post("/jobs/sync", headers=self.headers_a)
            self.assertEqual(sync_res.status_code, 200, sync_res.text)
            payload = sync_res.json()
            self.assertEqual(payload["providers_succeeded"], ["Fake Public Feed"])
            self.assertEqual(payload["added_count"], 1)
            self.assertEqual(payload["duplicates_skipped"], 1)

            # Second sync skips all existing public rows
            sync_res2 = self.client.post("/jobs/sync", headers=self.headers_a)
            self.assertEqual(sync_res2.status_code, 200)
            self.assertEqual(sync_res2.json()["added_count"], 0)
            self.assertEqual(sync_res2.json()["duplicates_skipped"], 2)

        # Both User A and User B see the shared public feed listing
        disc_b = self.client.get(
            "/jobs/discover?q=OpenStack+India+Labs", headers=self.headers_b
        ).json()
        self.assertEqual(len(disc_b["opportunities"]), 1)
        public_id = disc_b["opportunities"][0]["id"]
        self.assertFalse(disc_b["opportunities"][0]["is_manual_import"])

        # Public feed listing cannot be deleted by a student (403)
        del_pub = self.client.delete(f"/jobs/{public_id}", headers=self.headers_a)
        self.assertEqual(del_pub.status_code, 403)


if __name__ == "__main__":
    unittest.main()
