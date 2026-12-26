import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.rate_limiter import rate_limiter
from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.dsa_completion import DSACompletion
from app.models.dsa_problem import DSAProblem
from app.models.skill import Skill
from app.models.user import User
from app.services.ai_provider_service import AIProviderError, GeminiProvider


class TestAIAssistantAPI(unittest.TestCase):
    """Transactional integration tests for Phase 3 AI Placement Assistant."""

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
            name="AI Test Student A",
            email="test_ai_student_a@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Backend Developer",
        )
        self.user_b = User(
            name="AI Test Student B",
            email="test_ai_student_b@example.com",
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
        self.assertIn(self.client.get("/assistant/overview").status_code, (401, 403))
        self.assertIn(self.client.get("/assistant/skill-gaps").status_code, (401, 403))
        self.assertIn(
            self.client.post("/assistant/chat", json={"message": "Hello"}).status_code,
            (401, 403),
        )

    def test_overview_skill_gaps_daily_plan_and_roadmap_apply(self) -> None:
        now = datetime.now(timezone.utc)
        # Seed mastered Arrays (5 solved) and weak Graphs (1 Revision) + 2 skills
        arrays = [
            DSAProblem(
                user_id=self.user_a.id,
                title=f"Array Q{i}",
                topic="Arrays",
                difficulty=diff,
                status="Solved",
                created_at=now - timedelta(days=i),
            )
            for i, diff in enumerate(["Easy", "Medium", "Medium", "Hard", "Medium"], start=1)
        ]
        weak_graph = DSAProblem(
            user_id=self.user_a.id,
            title="Course Schedule",
            topic="Graphs",
            difficulty="Medium",
            status="Revision",
            created_at=now - timedelta(days=4),
        )
        self.db.add_all(arrays + [weak_graph])
        self.db.flush()
        for p in arrays:
            self.db.add(DSACompletion(problem_id=p.id, user_id=self.user_a.id, completed_at=now))

        # Add Postgres (alias for SQL & PostgreSQL) and FastAPI (alias for REST APIs & Backend)
        self.db.add_all(
            [
                Skill(
                    user_id=self.user_a.id,
                    skill_name="Postgres",
                    proficiency=85,
                    status="Completed",
                ),
                Skill(
                    user_id=self.user_a.id,
                    skill_name="FastAPI",
                    proficiency=45,
                    status="Learning",
                ),
            ]
        )
        self.db.commit()

        # 1. Overview
        ov = self.client.get("/assistant/overview", headers=self.headers_a)
        self.assertEqual(ov.status_code, 200)
        ov_data = ov.json()
        self.assertEqual(ov_data["snapshot"]["target_role"], "Backend Developer")
        self.assertEqual(ov_data["snapshot"]["dsa_solved"], 5)
        self.assertIn("Graphs", ov_data["snapshot"]["weak_topics"])

        # 2. Skill gap analysis with alias matching
        sg = self.client.get("/assistant/skill-gaps", headers=self.headers_a)
        self.assertEqual(sg.status_code, 200)
        sg_data = sg.json()
        skill_map = {item["skill_name"]: item for item in sg_data["skills"]}
        self.assertEqual(skill_map["SQL & PostgreSQL"]["status"], "Strong")
        self.assertEqual(skill_map["REST APIs & Backend"]["status"], "Needs Improvement")
        self.assertEqual(skill_map["Docker & Linux"]["status"], "Missing")

        # 3. Intelligent DSA recommendations exclude mastered topic (Arrays)
        recs = self.client.get("/assistant/dsa-recommendations", headers=self.headers_a)
        self.assertEqual(recs.status_code, 200)
        recs_data = recs.json()
        self.assertIn("Arrays", recs_data["mastered_topics_excluded"])
        for item in recs_data["recommendations"]:
            if item["kind"] == "practice_suggestion":
                self.assertNotEqual(item["topic"], "Arrays")

        # 4. Daily study plan + apply to daily_tasks
        plan_res = self.client.post(
            "/assistant/daily-plan",
            headers=self.headers_a,
            json={"available_minutes": 120, "focus": "balanced"},
        )
        self.assertEqual(plan_res.status_code, 200)
        plan = plan_res.json()
        self.assertGreaterEqual(len(plan["blocks"]), 2)
        self.assertEqual(plan["blocks"][0]["category"], "Revision")

        apply_res = self.client.post(
            "/assistant/daily-plan/apply",
            headers=self.headers_a,
            json={"tasks": [b["title"] for b in plan["blocks"]]},
        )
        self.assertEqual(apply_res.status_code, 201)
        self.assertEqual(apply_res.json()["created_count"], len(plan["blocks"]))

        # 5. Dynamic roadmap + apply (and duplicate skip on second apply)
        rm_res = self.client.post(
            "/assistant/roadmap/generate",
            headers=self.headers_a,
            json={"duration_weeks": 4, "hours_per_day": 2},
        )
        self.assertEqual(rm_res.status_code, 200)
        rm = rm_res.json()
        self.assertEqual(len(rm["milestones"]), 4)

        apply_rm_1 = self.client.post(
            "/assistant/roadmap/apply",
            headers=self.headers_a,
            json={"milestones": rm["milestones"]},
        )
        self.assertEqual(apply_rm_1.status_code, 201)
        self.assertEqual(apply_rm_1.json()["created_count"], 4)

        apply_rm_2 = self.client.post(
            "/assistant/roadmap/apply",
            headers=self.headers_a,
            json={"milestones": rm["milestones"]},
        )
        self.assertEqual(apply_rm_2.status_code, 201)
        self.assertEqual(apply_rm_2.json()["created_count"], 0)
        self.assertEqual(apply_rm_2.json()["skipped_duplicates"], 4)

    def test_chat_persistence_isolation_fallback_and_rate_limit(self) -> None:
        # Force deterministic fallback mode cleanly
        with patch.dict(os.environ, {"AI_PROVIDER": "fallback"}, clear=False):
            # Blank message rejected
            blank = self.client.post(
                "/assistant/chat",
                headers=self.headers_a,
                json={"message": "   "},
            )
            self.assertEqual(blank.status_code, 422)

            # First chat creates session
            first = self.client.post(
                "/assistant/chat",
                headers=self.headers_a,
                json={"message": "Explain Dynamic Programming for placement interviews."},
            )
            self.assertEqual(first.status_code, 200)
            first_data = first.json()
            session_id = first_data["session_id"]
            self.assertEqual(first_data["assistant_message"]["provider"], "deterministic_fallback")
            self.assertIn("Dynamic Programming", first_data["assistant_message"]["content"])

            # Follow-up in same session persists history
            second = self.client.post(
                "/assistant/chat",
                headers=self.headers_a,
                json={"session_id": session_id, "message": "Analyze my progress summary"},
            )
            self.assertEqual(second.status_code, 200)
            self.assertEqual(second.json()["session_id"], session_id)

            detail = self.client.get(
                f"/assistant/chat/sessions/{session_id}",
                headers=self.headers_a,
            )
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(len(detail.json()["messages"]), 4)

            # User B isolation: cannot read, append to, or delete User A's session
            self.assertEqual(
                self.client.get(f"/assistant/chat/sessions/{session_id}", headers=self.headers_b).status_code,
                404,
            )
            self.assertEqual(
                self.client.post(
                    "/assistant/chat",
                    headers=self.headers_b,
                    json={"session_id": session_id, "message": "Peek"},
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.delete(f"/assistant/chat/sessions/{session_id}", headers=self.headers_b).status_code,
                404,
            )

            # User A deletes own session
            self.assertEqual(
                self.client.delete(f"/assistant/chat/sessions/{session_id}", headers=self.headers_a).status_code,
                204,
            )

        # Graceful fallback when configured external provider fails
        with patch.dict(
            os.environ,
            {"AI_PROVIDER": "gemini", "GEMINI_API_KEY": "fake-test-key"},
            clear=False,
        ):
            with patch.object(
                GeminiProvider,
                "generate",
                side_effect=AIProviderError("Simulated network failure"),
            ):
                fb = self.client.post(
                    "/assistant/chat",
                    headers=self.headers_a,
                    json={"message": "What are my skill gaps?"},
                )
                self.assertEqual(fb.status_code, 200)
                self.assertTrue(fb.json()["fallback_used"])
                self.assertEqual(fb.json()["assistant_message"]["provider"], "deterministic_fallback")

        # Rate limit enforcement
        with patch("app.routers.ai_assistant.CHAT_RATE_LIMIT_MAX", 1):
            rate_limiter.reset()
            with patch.dict(os.environ, {"AI_PROVIDER": "fallback"}, clear=False):
                ok_res = self.client.post(
                    "/assistant/chat",
                    headers=self.headers_b,
                    json={"message": "Hello mentor"},
                )
                self.assertEqual(ok_res.status_code, 200)

                limited_res = self.client.post(
                    "/assistant/chat",
                    headers=self.headers_b,
                    json={"message": "Second rapid message"},
                )
                self.assertEqual(limited_res.status_code, 429)
                self.assertIn("Retry-After", limited_res.headers)

    def test_gemini_provider_parses_response_cleanly(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": "Focus on Graphs and PostgreSQL indexing."}]
                    }
                }
            ]
        }
        provider = GeminiProvider(api_key="test-key", model_name="gemini-2.0-flash")
        with patch("app.services.ai_provider_service.httpx.post", return_value=mock_response):
            result = provider.generate("system", [], "What should I study?")
        self.assertEqual(result.provider, "gemini")
        self.assertEqual(result.content, "Focus on Graphs and PostgreSQL indexing.")
        self.assertFalse(result.fallback_used)


if __name__ == "__main__":
    unittest.main()
