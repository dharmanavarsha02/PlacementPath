import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.coding_profile import CodingProfile
from app.models.user import User
from app.services.leetcode_service import (
    LeetCodeRateLimitError,
    LeetCodeServiceError,
    LeetCodeUserNotFoundError,
)


class TestCodingProfilesAPI(unittest.TestCase):
    """Transactional integration tests against PostgreSQL (rolled back after each test)."""

    def setUp(self) -> None:
        assert engine is not None, "DATABASE_URL must be configured to run integration tests."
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

        # Create two isolated test users inside the rolled-back transaction
        self.user_a = User(
            name="Test Student A",
            email="test_cp_student_a@example.com",
            hashed_password=hash_password("TestPass123!"),
        )
        self.user_b = User(
            name="Test Student B",
            email="test_cp_student_b@example.com",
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
        res = self.client.get("/coding-profiles/")
        self.assertIn(res.status_code, (401, 403))

        res_summary = self.client.get("/coding-profiles/summary")
        self.assertIn(res_summary.status_code, (401, 403))

    def test_empty_summary_lists_platform_capabilities(self) -> None:
        res = self.client.get("/coding-profiles/summary", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["connected_count"], 0)
        self.assertEqual(body["combined_total_solved"], 0)
        platform_ids = {p["id"] for p in body["platforms"]}
        self.assertEqual(platform_ids, {"leetcode", "geeksforgeeks", "hackerrank"})

    def test_connect_leetcode_validation_and_errors(self) -> None:
        # Invalid handle format rejected
        bad = self.client.post(
            "/coding-profiles/connect",
            headers=self.headers_a,
            json={"platform": "leetcode", "username": "../invalid user"},
        )
        self.assertEqual(bad.status_code, 422)

        # Manual stats rejected for LeetCode (no fabrication)
        fabricated = self.client.post(
            "/coding-profiles/connect",
            headers=self.headers_a,
            json={"platform": "leetcode", "username": "coder1", "total_solved": 999},
        )
        self.assertEqual(fabricated.status_code, 422)

        # Missing LeetCode user -> 404
        with patch(
            "app.routers.coding_profile.get_leetcode_stats",
            side_effect=LeetCodeUserNotFoundError("Not found"),
        ):
            not_found = self.client.post(
                "/coding-profiles/connect",
                headers=self.headers_a,
                json={"platform": "leetcode", "username": "nonexistent_handle_xyz"},
            )
            self.assertEqual(not_found.status_code, 404)

        # Upstream outage -> 503
        with patch(
            "app.routers.coding_profile.get_leetcode_stats",
            side_effect=LeetCodeServiceError("Upstream unavailable"),
        ):
            outage = self.client.post(
                "/coding-profiles/connect",
                headers=self.headers_a,
                json={"platform": "leetcode", "username": "valid_user"},
            )
            self.assertEqual(outage.status_code, 503)

    def test_leetcode_connect_sync_cooldown_and_ownership(self) -> None:
        initial_stats = {
            "username": "AliceCoder",
            "total_solved": 100,
            "easy_solved": 45,
            "medium_solved": 45,
            "hard_solved": 10,
        }
        with patch(
            "app.routers.coding_profile.get_leetcode_stats",
            return_value=initial_stats,
        ):
            res = self.client.post(
                "/coding-profiles/connect",
                headers=self.headers_a,
                json={
                    "platform": "leetcode",
                    "username": "@alicecoder",
                    "target_solved": 200,
                },
            )

        self.assertEqual(res.status_code, 201)
        profile = res.json()
        profile_id = profile["id"]
        self.assertEqual(profile["username"], "AliceCoder")
        self.assertEqual(profile["total_solved"], 100)
        self.assertEqual(profile["goal_progress_percent"], 50)
        self.assertEqual(profile["sync_mode"], "auto_public")
        self.assertFalse(profile["is_verified"])
        self.assertEqual(profile["last_sync_status"], "synced")
        self.assertIsNotNone(profile["last_synced"])

        # Duplicate platform connection rejected with 409
        dup = self.client.post(
            "/coding-profiles/connect",
            headers=self.headers_a,
            json={"platform": "leetcode", "username": "other"},
        )
        self.assertEqual(dup.status_code, 409)

        # Ownership enforcement: User B cannot sync, update, or delete User A's profile
        self.assertEqual(
            self.client.post(f"/coding-profiles/{profile_id}/sync", headers=self.headers_b).status_code,
            404,
        )
        self.assertEqual(
            self.client.patch(
                f"/coding-profiles/{profile_id}",
                headers=self.headers_b,
                json={"target_solved": 50},
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"/coding-profiles/{profile_id}", headers=self.headers_b).status_code,
            404,
        )

        # Immediate re-sync triggers 30s cooldown (429)
        cooldown_res = self.client.post(
            f"/coding-profiles/{profile_id}/sync",
            headers=self.headers_a,
        )
        self.assertEqual(cooldown_res.status_code, 429)
        self.assertIn("Retry-After", cooldown_res.headers)

        # Backdate last_synced to test successful refresh
        db_profile = self.db.get(CodingProfile, profile_id)
        db_profile.last_synced = datetime.now(timezone.utc) - timedelta(seconds=60)
        self.db.commit()

        updated_stats = {
            "username": "AliceCoder",
            "total_solved": 105,
            "easy_solved": 47,
            "medium_solved": 47,
            "hard_solved": 11,
        }
        with patch(
            "app.routers.coding_profile.get_leetcode_stats",
            return_value=updated_stats,
        ):
            synced = self.client.post(
                f"/coding-profiles/{profile_id}/sync",
                headers=self.headers_a,
            )
        self.assertEqual(synced.status_code, 200)
        self.assertEqual(synced.json()["total_solved"], 105)
        self.assertEqual(synced.json()["goal_progress_percent"], 52)

        # Upstream rate limit preserves saved stats and records last_sync_error
        db_profile = self.db.get(CodingProfile, profile_id)
        db_profile.last_synced = datetime.now(timezone.utc) - timedelta(seconds=60)
        self.db.commit()
        with patch(
            "app.routers.coding_profile.get_leetcode_stats",
            side_effect=LeetCodeRateLimitError("Rate limited"),
        ):
            failed_sync = self.client.post(
                f"/coding-profiles/{profile_id}/sync",
                headers=self.headers_a,
            )
        self.assertEqual(failed_sync.status_code, 429)
        listed = self.client.get("/coding-profiles/", headers=self.headers_a).json()
        self.assertEqual(listed[0]["total_solved"], 105)
        self.assertEqual(listed[0]["last_sync_status"], "failed")
        self.assertIn("Rate limited", listed[0]["last_sync_error"])

        # Manual stat edits on LeetCode are blocked (400)
        manual_edit = self.client.patch(
            f"/coding-profiles/{profile_id}",
            headers=self.headers_a,
            json={"total_solved": 500},
        )
        self.assertEqual(manual_edit.status_code, 400)

        # Goal update on LeetCode succeeds
        goal_edit = self.client.patch(
            f"/coding-profiles/{profile_id}",
            headers=self.headers_a,
            json={"target_solved": 210},
        )
        self.assertEqual(goal_edit.status_code, 200)
        self.assertEqual(goal_edit.json()["target_solved"], 210)
        self.assertEqual(goal_edit.json()["goal_progress_percent"], 50)

    def test_manual_platform_connect_update_and_disconnect(self) -> None:
        # Connect GeeksforGeeks with difficulty counts (total auto-computed)
        res = self.client.post(
            "/coding-profiles/connect",
            headers=self.headers_a,
            json={
                "platform": "geeksforgeeks",
                "username": "alice_gfg",
                "target_solved": 100,
                "easy_solved": 20,
                "medium_solved": 15,
                "hard_solved": 5,
            },
        )
        self.assertEqual(res.status_code, 201)
        gfg = res.json()
        self.assertEqual(gfg["total_solved"], 40)
        self.assertEqual(gfg["goal_progress_percent"], 40)
        self.assertEqual(gfg["sync_mode"], "manual")
        self.assertFalse(gfg["supports_auto_sync"])
        self.assertEqual(gfg["profile_url"], "https://www.geeksforgeeks.org/user/alice_gfg/")

        # Auto-sync endpoint rejects manual platform with 400
        sync_res = self.client.post(
            f"/coding-profiles/{gfg['id']}/sync",
            headers=self.headers_a,
        )
        self.assertEqual(sync_res.status_code, 400)

        # Inconsistent manual total rejected with 422
        bad_update = self.client.patch(
            f"/coding-profiles/{gfg['id']}",
            headers=self.headers_a,
            json={"easy_solved": 30, "medium_solved": 20, "hard_solved": 10, "total_solved": 50},
        )
        self.assertEqual(bad_update.status_code, 422)

        # Valid manual update recalculates total & goal progress
        good_update = self.client.patch(
            f"/coding-profiles/{gfg['id']}",
            headers=self.headers_a,
            json={"easy_solved": 30, "medium_solved": 25, "hard_solved": 5},
        )
        self.assertEqual(good_update.status_code, 200)
        self.assertEqual(good_update.json()["total_solved"], 60)
        self.assertEqual(good_update.json()["goal_progress_percent"], 60)

        # Disconnect succeeds
        del_res = self.client.delete(
            f"/coding-profiles/{gfg['id']}",
            headers=self.headers_a,
        )
        self.assertEqual(del_res.status_code, 200)
        remaining = self.client.get("/coding-profiles/", headers=self.headers_a).json()
        self.assertEqual(remaining, [])


if __name__ == "__main__":
    unittest.main()
