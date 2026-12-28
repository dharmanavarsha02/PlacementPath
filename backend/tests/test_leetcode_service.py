import unittest
from unittest.mock import MagicMock, patch

import httpx

from app.services.leetcode_service import (
    LeetCodeRateLimitError,
    LeetCodeServiceError,
    LeetCodeUserNotFoundError,
    get_leetcode_stats,
)


class TestLeetCodeService(unittest.TestCase):
    def test_rejects_invalid_username_before_http_call(self) -> None:
        with patch("app.services.leetcode_service.httpx.post") as mock_post:
            with self.assertRaises(LeetCodeUserNotFoundError):
                get_leetcode_stats("../bad user")
            mock_post.assert_not_called()

    def test_parses_valid_graphql_response(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "data": {
                "matchedUser": {
                    "username": "TestUser",
                    "submitStats": {
                        "acSubmissionNum": [
                            {"difficulty": "All", "count": 120},
                            {"difficulty": "Easy", "count": 50},
                            {"difficulty": "Medium", "count": 55},
                            {"difficulty": "Hard", "count": 15},
                        ]
                    },
                }
            }
        }
        with patch("app.services.leetcode_service.httpx.post", return_value=mock_response):
            stats = get_leetcode_stats("testuser")

        self.assertEqual(
            stats,
            {
                "username": "TestUser",
                "total_solved": 120,
                "easy_solved": 50,
                "medium_solved": 55,
                "hard_solved": 15,
            },
        )

    def test_handles_rate_limit_429(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 429
        with patch("app.services.leetcode_service.httpx.post", return_value=mock_response):
            with self.assertRaises(LeetCodeRateLimitError):
                get_leetcode_stats("valid_user")

    def test_handles_timeout(self) -> None:
        with patch(
            "app.services.leetcode_service.httpx.post",
            side_effect=httpx.TimeoutException("timed out"),
        ):
            with self.assertRaises(LeetCodeServiceError):
                get_leetcode_stats("valid_user")

    def test_handles_missing_matched_user(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": {"matchedUser": None}}
        with patch("app.services.leetcode_service.httpx.post", return_value=mock_response):
            with self.assertRaises(LeetCodeUserNotFoundError):
                get_leetcode_stats("nobody_exists_here")

    def test_handles_incomplete_difficulty_stats(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "data": {
                "matchedUser": {
                    "username": "PartialUser",
                    "submitStats": {
                        "acSubmissionNum": [
                            {"difficulty": "All", "count": 10},
                        ]
                    },
                }
            }
        }
        with patch("app.services.leetcode_service.httpx.post", return_value=mock_response):
            with self.assertRaises(LeetCodeServiceError):
                get_leetcode_stats("PartialUser")


if __name__ == "__main__":
    unittest.main()
