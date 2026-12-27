from datetime import date, datetime, timedelta, timezone
import time
import unittest

import jwt
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.rate_limiter import rate_limiter
from app.core.security import ALGORITHM, SECRET_KEY, create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.application import Application
from app.models.dsa_completion import DSACompletion
from app.models.dsa_problem import DSAProblem
from app.models.skill import Skill
from app.models.user import User


class TestSecurityAndProductionReadiness(unittest.TestCase):
    """Phase 9 security hardening, health, rate limiting, and realistic-volume tests."""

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

        self.user = User(
            name="Security Test User",
            email="sec_test@example.com",
            hashed_password=hash_password("SecurePass123!"),
            target_role="Software Developer",
        )
        self.disabled_user = User(
            name="Disabled User",
            email="disabled_test@example.com",
            hashed_password=hash_password("SecurePass123!"),
            is_active=False,
        )
        self.db.add_all([self.user, self.disabled_user])
        self.db.commit()

        self.headers = {"Authorization": f"Bearer {create_access_token(self.user.id)}"}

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

    def test_health_and_readiness_endpoints_and_security_headers(self) -> None:
        h = self.client.get("/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json()["status"], "ok")
        self.assertIn("ai_provider_mode", h.json())

        # Verify mandatory HTTP security headers
        self.assertEqual(h.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(h.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(h.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertIn("default-src 'none'", h.headers.get("Content-Security-Policy", ""))
        self.assertIn("camera=()", h.headers.get("Permissions-Policy", ""))

        r = self.client.get("/health/ready")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ready")
        self.assertEqual(r.json()["database"], "connected")

    def test_college_and_faculty_endpoints_are_removed(self) -> None:
        for path in (
            "/college/my-enrollment",
            "/college/faculty/overview",
            "/college/admin/overview",
        ):
            self.assertEqual(
                self.client.get(path, headers=self.headers).status_code,
                404,
                f"Expected {path} to be removed (404)",
            )

    def test_jwt_expiration_tampering_and_deactivated_account_rejection(self) -> None:
        # Expired token rejected
        expired_token = jwt.encode(
            {
                "sub": str(self.user.id),
                "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
            },
            SECRET_KEY,
            algorithm=ALGORITHM,
        )
        self.assertEqual(
            self.client.get(
                "/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
            ).status_code,
            401,
        )

        # Tampered signature rejected
        bad_token = jwt.encode(
            {
                "sub": str(self.user.id),
                "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
            },
            "wrong-signing-key",
            algorithm=ALGORITHM,
        )
        self.assertEqual(
            self.client.get(
                "/auth/me", headers={"Authorization": f"Bearer {bad_token}"}
            ).status_code,
            401,
        )

        # Deactivated user cannot log in or use an existing JWT
        login_disabled = self.client.post(
            "/auth/login",
            json={"email": self.disabled_user.email, "password": "SecurePass123!"},
        )
        self.assertEqual(login_disabled.status_code, 403)

        disabled_token = create_access_token(self.disabled_user.id)
        self.assertEqual(
            self.client.get(
                "/auth/me", headers={"Authorization": f"Bearer {disabled_token}"}
            ).status_code,
            403,
        )

    def test_login_rate_limiting_blocks_brute_force(self) -> None:
        # First 20 attempts allowed (returning 401 for bad password), 21st returns 429
        for _ in range(20):
            res = self.client.post(
                "/auth/login",
                json={"email": self.user.email, "password": "WrongPassword!"},
            )
            self.assertEqual(res.status_code, 401)

        blocked = self.client.post(
            "/auth/login",
            json={"email": self.user.email, "password": "WrongPassword!"},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Retry-After", blocked.headers)

    def test_resume_upload_rejects_spoofed_non_pdf_payload(self) -> None:
        spoofed = self.client.post(
            "/portfolio/resume",
            files={"file": ("evil.pdf", b"<script>alert(1)</script>", "application/pdf")},
            headers=self.headers,
        )
        self.assertEqual(spoofed.status_code, 400)

        wrong_ext = self.client.post(
            "/portfolio/resume",
            files={"file": ("shell.exe", b"%PDF-1.4 fake", "application/octet-stream")},
            headers=self.headers,
        )
        self.assertEqual(wrong_ext.status_code, 400)

    def test_pagination_and_realistic_student_data_volume_performance(self) -> None:
        now = datetime.now(timezone.utc)
        topics = [
            "Arrays", "Strings", "Hashing", "Trees", "Graphs",
            "Dynamic Programming", "Binary Search", "Two Pointers",
        ]
        # Seed 50 DSA problems + completions, 15 skills, 12 applications
        for i in range(50):
            prob = DSAProblem(
                user_id=self.user.id,
                title=f"Benchmark Problem #{i + 1}",
                topic=topics[i % len(topics)],
                difficulty=("Easy", "Medium", "Hard")[i % 3],
                status="Solved" if i < 40 else "Attempted",
            )
            self.db.add(prob)
            self.db.flush()
            if i < 40:
                self.db.add(
                    DSACompletion(
                        user_id=self.user.id,
                        problem_id=prob.id,
                        completed_at=now - timedelta(days=i % 28),
                    )
                )

        for i in range(15):
            self.db.add(
                Skill(
                    user_id=self.user.id,
                    skill_name=f"Skill_{i + 1}",
                    proficiency=50 + (i % 5) * 10,
                    status="Completed" if i % 2 == 0 else "Learning",
                )
            )

        for i in range(12):
            self.db.add(
                Application(
                    user_id=self.user.id,
                    company_name=f"Company {i + 1}",
                    job_role="Software Engineer Intern",
                    application_date=date.today() - timedelta(days=i),
                    status=("Applied", "Assessment", "Interview")[i % 3],
                )
            )
        self.db.commit()

        # Verify pagination works on /dsa and /applications
        page1 = self.client.get("/dsa?limit=10&offset=0", headers=self.headers)
        page2 = self.client.get("/dsa?limit=10&offset=10", headers=self.headers)
        self.assertEqual(page1.status_code, 200)
        self.assertEqual(len(page1.json()), 10)
        self.assertEqual(len(page2.json()), 10)
        self.assertNotEqual(page1.json()[0]["id"], page2.json()[0]["id"])

        apps_page = self.client.get("/applications?limit=5&offset=0", headers=self.headers)
        self.assertEqual(apps_page.status_code, 200)
        self.assertEqual(len(apps_page.json()), 5)

        # Verify Readiness Dashboard computes accurately and fast under realistic data load
        started = time.perf_counter()
        ready = self.client.get("/readiness/overview", headers=self.headers)
        elapsed_ms = (time.perf_counter() - started) * 1000
        self.assertEqual(ready.status_code, 200)
        self.assertGreater(ready.json()["overall_score"], 20)
        self.assertLess(elapsed_ms, 3000, f"Readiness took too long: {elapsed_ms:.1f}ms")


if __name__ == "__main__":
    unittest.main()
