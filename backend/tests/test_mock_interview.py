import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.rate_limiter import rate_limiter
from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.user import User
from app.services.interview_prep_service import (
    INTERVIEW_QUESTION_BANK,
    QUESTION_BY_KEY,
    evaluate_interview_answer,
)


class TestMockInterviewAPI(unittest.TestCase):
    """Transactional integration tests for Phase 5 AI Interview Preparation."""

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
            name="Interview Student A",
            email="test_iv_a@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Backend Developer",
        )
        self.user_b = User(
            name="Interview Student B",
            email="test_iv_b@example.com",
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
        rate_limiter.reset()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()

    @classmethod
    def tearDownClass(cls) -> None:
        if engine is not None:
            engine.dispose()

    def test_requires_authentication(self) -> None:
        self.assertIn(self.client.get("/interviews/ai/analytics").status_code, (401, 403))
        self.assertIn(
            self.client.post("/interviews/ai/sessions", json={}).status_code,
            (401, 403),
        )

    def test_question_bank_covers_all_required_domains(self) -> None:
        categories = {q.category for q in INTERVIEW_QUESTION_BANK}
        for required in (
            "Java",
            "DSA",
            "DBMS",
            "OS",
            "Computer Networks",
            "OOP",
            "Behavioral & HR",
        ):
            self.assertIn(required, categories)

    def test_evaluation_distinguishes_strong_vs_non_answer(self) -> None:
        q = QUESTION_BY_KEY["java-hashmap-internals"]
        with patch.dict(os.environ, {"AI_PROVIDER": "fallback"}, clear=False):
            weak = evaluate_interview_answer(q, "idk skip")
            strong = evaluate_interview_answer(
                q,
                (
                    "In Java 8+, HashMap stores entries in an array of buckets using hashCode() to compute the bucket index. "
                    "When collisions occur, equals() checks keys and entries chain in a linked list; once a bucket exceeds 8 entries "
                    "it treeifies into a Red-Black tree giving O(log n) worst-case lookup instead of O(n), while average lookup is O(1). "
                    "When load factor 0.75 is exceeded, capacity doubles and keys are rehashed."
                ),
            )
        self.assertLessEqual(weak["score"], 15)
        self.assertGreaterEqual(strong["score"], 85)
        self.assertEqual(len(strong["missed_concepts"]), 0)

    def test_full_mock_session_lifecycle_isolation_and_analytics(self) -> None:
        with patch.dict(os.environ, {"AI_PROVIDER": "fallback"}, clear=False):
            # 1. Start a 2-question Java mock session
            start_res = self.client.post(
                "/interviews/ai/sessions",
                headers=self.headers_a,
                json={
                    "target_role": "Backend Developer",
                    "category": "Java",
                    "difficulty": "Mixed",
                    "question_count": 2,
                },
            )
            self.assertEqual(start_res.status_code, 201)
            session = start_res.json()
            session_id = session["id"]
            self.assertEqual(session["status"], "in_progress")
            self.assertEqual(len(session["answers"]), 2)
            # Reference answer hidden before submitting
            self.assertIsNone(session["answers"][0]["reference_answer"])

            # 2. Cross-user isolation: User B gets 404
            self.assertEqual(
                self.client.get(
                    f"/interviews/ai/sessions/{session_id}",
                    headers=self.headers_b,
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.post(
                    f"/interviews/ai/sessions/{session_id}/answers/{session['answers'][0]['id']}",
                    headers=self.headers_b,
                    json={"user_answer": "Trying to answer another user's session."},
                ).status_code,
                404,
            )

            # 3. Submit answer 1
            ans1_id = session["answers"][0]["id"]
            sub1 = self.client.post(
                f"/interviews/ai/sessions/{session_id}/answers/{ans1_id}",
                headers=self.headers_a,
                json={
                    "user_answer": (
                        "In Java, hashCode determines the bucket index and equals compares keys on collision. "
                        "Java 8 converts long linked list chains into a Red-Black tree for O(log n) lookup, "
                        "and resizing happens when load factor 0.75 is crossed."
                    )
                },
            )
            self.assertEqual(sub1.status_code, 200)
            s1 = sub1.json()
            self.assertEqual(s1["answered_questions"], 1)
            self.assertEqual(s1["status"], "in_progress")
            self.assertIsNotNone(s1["answers"][0]["score"])
            self.assertIsNotNone(s1["answers"][0]["reference_answer"])

            # 4. Submit answer 2 -> auto-completes session!
            ans2_id = session["answers"][1]["id"]
            sub2 = self.client.post(
                f"/interviews/ai/sessions/{session_id}/answers/{ans2_id}",
                headers=self.headers_a,
                json={
                    "user_answer": (
                        "Each thread has its own stack storing frames and local variables, whereas objects live on the shared heap. "
                        "Garbage collection removes unreachable objects from GC roots using generational young Eden and old regions."
                    )
                },
            )
            self.assertEqual(sub2.status_code, 200)
            s2 = sub2.json()
            self.assertEqual(s2["status"], "completed")
            self.assertEqual(s2["answered_questions"], 2)
            self.assertIsNotNone(s2["average_score"])
            self.assertIsNotNone(s2["overall_feedback"])

            # 5. Analytics reflects completed session & Java domain performance
            an_res = self.client.get("/interviews/ai/analytics", headers=self.headers_a)
            self.assertEqual(an_res.status_code, 200)
            an = an_res.json()
            self.assertEqual(an["completed_sessions"], 1)
            self.assertEqual(an["total_evaluated_answers"], 2)
            self.assertEqual(len(an["score_trend"]), 1)
            self.assertEqual(an["category_performance"][0]["category"], "Java")

            # 6. Existing /interviews/progress endpoint still works cleanly
            prog = self.client.post(
                "/interviews/progress",
                headers=self.headers_a,
                json={"question_id": "dsa-1"},
            )
            self.assertEqual(prog.status_code, 201)

            # 7. Delete session
            del_res = self.client.delete(
                f"/interviews/ai/sessions/{session_id}",
                headers=self.headers_a,
            )
            self.assertEqual(del_res.status_code, 204)


if __name__ == "__main__":
    unittest.main()
