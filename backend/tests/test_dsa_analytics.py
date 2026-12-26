import unittest
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.activity import Activity
from app.models.dsa_completion import DSACompletion
from app.models.dsa_problem import DSAProblem
from app.models.user import User
from app.models.user_settings import UserSettings
from app.services.dsa_analytics_service import compute_next_revision_interval_days


class TestDSAAnalyticsAPI(unittest.TestCase):
    """Transactional integration tests against PostgreSQL (rolled back after each test)."""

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
            name="Analytics Student A",
            email="test_dsa_analytics_a@example.com",
            hashed_password=hash_password("TestPass123!"),
        )
        self.user_b = User(
            name="Analytics Student B",
            email="test_dsa_analytics_b@example.com",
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
        self.assertIn(self.client.get("/dsa/analytics/overview").status_code, (401, 403))
        self.assertIn(self.client.get("/dsa/analytics/targets").status_code, (401, 403))

    def test_empty_user_analytics_is_safe_and_complete(self) -> None:
        res = self.client.get("/dsa/analytics/overview", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        body = res.json()

        self.assertEqual(body["total_tracked"], 0)
        self.assertEqual(body["solved_count"], 0)
        self.assertEqual(body["completion_rate"], 0)
        self.assertEqual(body["consistency"]["consistency_score"], 0)
        self.assertEqual(len(body["weekly_progress"]), 8)
        self.assertEqual(len(body["monthly_progress"]), 6)
        self.assertEqual(len(body["consistency"]["daily_series_30d"]), 30)
        self.assertGreaterEqual(len(body["uncovered_core_topics"]), 10)
        self.assertGreaterEqual(len(body["methodology"]), 4)
        self.assertGreater(len(body["recommendations"]), 0)

    def test_targets_update_validation_and_settings_sync(self) -> None:
        # Pre-create settings row to verify daily_dsa_goal sync
        self.db.add(UserSettings(user_id=self.user_a.id, daily_dsa_goal=2))
        self.db.commit()

        # Invalid percentage sum ( != 100 ) rejected
        bad = self.client.put(
            "/dsa/analytics/targets",
            headers=self.headers_a,
            json={
                "daily_target": 3,
                "weekly_target": 15,
                "monthly_target": 60,
                "total_target": 200,
                "target_easy_pct": 40,
                "target_medium_pct": 40,
                "target_hard_pct": 10,
            },
        )
        self.assertEqual(bad.status_code, 422)

        # Valid target update succeeds
        good = self.client.put(
            "/dsa/analytics/targets",
            headers=self.headers_a,
            json={
                "daily_target": 4,
                "weekly_target": 20,
                "monthly_target": 75,
                "total_target": 250,
                "target_easy_pct": 25,
                "target_medium_pct": 55,
                "target_hard_pct": 20,
            },
        )
        self.assertEqual(good.status_code, 200)
        data = good.json()
        self.assertEqual(data["daily_target"], 4)
        self.assertEqual(data["total_target"], 250)
        self.assertEqual(data["target_medium_pct"], 55)

        settings_res = self.client.get("/settings/preferences", headers=self.headers_a)
        self.assertEqual(settings_res.status_code, 200)
        self.assertEqual(settings_res.json()["daily_dsa_goal"], 4)

    def test_topic_mastery_weak_topics_consistency_and_revisions(self) -> None:
        now = datetime.now(timezone.utc)

        # Strong topic: Arrays (5 solved across Easy/Medium/Hard)
        arrays_problems = [
            DSAProblem(
                user_id=self.user_a.id,
                title=f"Array Problem {i}",
                topic="Arrays",
                difficulty=diff,
                status="Solved",
                created_at=now - timedelta(days=i),
            )
            for i, diff in enumerate(
                ["Easy", "Medium", "Medium", "Hard", "Medium"], start=1
            )
        ]

        # Weak topic: Graphs (1 Revision, 2 Attempted, 0 Solved)
        graph_rev = DSAProblem(
            user_id=self.user_a.id,
            title="Course Schedule",
            topic="Graphs",
            difficulty="Medium",
            status="Revision",
            created_at=now - timedelta(days=5),
        )
        graph_att_1 = DSAProblem(
            user_id=self.user_a.id,
            title="Number of Islands",
            topic="Graphs",
            difficulty="Medium",
            status="Attempted",
            created_at=now - timedelta(days=2),
        )
        graph_att_2 = DSAProblem(
            user_id=self.user_a.id,
            title="Word Ladder",
            topic="Graphs",
            difficulty="Hard",
            status="Attempted",
            created_at=now - timedelta(days=1),
        )

        self.db.add_all(arrays_problems + [graph_rev, graph_att_1, graph_att_2])
        self.db.flush()

        # Add completions on consecutive recent days (including today)
        for idx, prob in enumerate(arrays_problems):
            self.db.add(
                DSACompletion(
                    problem_id=prob.id,
                    user_id=self.user_a.id,
                    completed_at=now - timedelta(days=idx),
                )
            )
            self.db.add(
                Activity(
                    user_id=self.user_a.id,
                    activity_type="problem-solved",
                    label=f"Solved {prob.title}",
                    created_at=now - timedelta(days=idx),
                )
            )
        self.db.commit()

        overview_res = self.client.get("/dsa/analytics/overview", headers=self.headers_a)
        self.assertEqual(overview_res.status_code, 200)
        overview = overview_res.json()

        self.assertEqual(overview["total_tracked"], 8)
        self.assertEqual(overview["solved_count"], 5)
        self.assertEqual(overview["attempted_count"], 2)
        self.assertEqual(overview["revision_status_count"], 1)

        # Arrays should be Strong; Graphs should be Weak
        by_topic = {item["topic"]: item for item in overview["topic_analysis"]}
        self.assertEqual(by_topic["Arrays"]["strength_band"], "Strong")
        self.assertGreaterEqual(by_topic["Arrays"]["mastery_score"], 75)
        self.assertEqual(by_topic["Graphs"]["strength_band"], "Weak")
        self.assertEqual(by_topic["Graphs"]["mastery_score"], 0)

        weak_names = [w["topic"] for w in overview["weak_topics"]]
        self.assertIn("Graphs", weak_names)

        # Consistency should reflect 5 consecutive days
        self.assertGreaterEqual(overview["consistency"]["current_streak_days"], 5)
        self.assertGreater(overview["consistency"]["consistency_score"], 0)

        # Revision queue should contain Course Schedule (Revision)
        queue_ids = [item["problem_id"] for item in overview["revision_queue"]]
        self.assertIn(graph_rev.id, queue_ids)

        # Ownership enforcement on spaced repetition logging
        other_rev = self.client.post(
            f"/dsa/analytics/revisions/{graph_rev.id}",
            headers=self.headers_b,
            json={"confidence": 4},
        )
        self.assertEqual(other_rev.status_code, 404)

        # Log low-confidence review (confidence=2) -> stays Revision, interval = 1d
        low_rev = self.client.post(
            f"/dsa/analytics/revisions/{graph_rev.id}",
            headers=self.headers_a,
            json={"confidence": 2, "notes": "Forgot topological sort cycle check."},
        )
        self.assertEqual(low_rev.status_code, 200)
        self.assertEqual(low_rev.json()["status"], "Revision")
        self.assertEqual(low_rev.json()["interval_days"], 1)

        # Log high-confidence review (confidence=4) -> promotes to Solved, expands interval
        high_rev = self.client.post(
            f"/dsa/analytics/revisions/{graph_rev.id}",
            headers=self.headers_a,
            json={"confidence": 4, "notes": "Solved cleanly with Kahn's BFS."},
        )
        self.assertEqual(high_rev.status_code, 200)
        self.assertEqual(high_rev.json()["status"], "Solved")
        self.assertEqual(high_rev.json()["revision_count"], 1)
        self.assertEqual(high_rev.json()["interval_days"], 3)

    def test_spaced_repetition_interval_curve(self) -> None:
        self.assertEqual(compute_next_revision_interval_days(0, 1, "Medium"), 1)
        self.assertEqual(compute_next_revision_interval_days(0, 2, "Easy"), 1)
        self.assertEqual(compute_next_revision_interval_days(0, 3, "Medium"), 1)
        self.assertEqual(compute_next_revision_interval_days(0, 4, "Medium"), 3)
        self.assertEqual(compute_next_revision_interval_days(2, 4, "Medium"), 14)
        # Hard problems tighten longer intervals by 0.8x
        self.assertLess(
            compute_next_revision_interval_days(3, 4, "Hard"),
            compute_next_revision_interval_days(3, 4, "Medium"),
        )


if __name__ == "__main__":
    unittest.main()
