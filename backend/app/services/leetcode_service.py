import re

import httpx


LEETCODE_URL = "https://leetcode.com/graphql"

LEETCODE_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Referer": "https://leetcode.com",
    "User-Agent": "PlacementPath/1.1 (Student Placement Prep Tracker)",
}

LEETCODE_QUERY = """
query userProfile($username: String!) {
    matchedUser(username: $username) {
        username
        submitStats {
            acSubmissionNum {
                difficulty
                count
            }
        }
    }
}
"""

USERNAME_REGEX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


class LeetCodeServiceError(RuntimeError):
    """Raised when LeetCode cannot be reached or returns an invalid payload."""


class LeetCodeRateLimitError(LeetCodeServiceError):
    """Raised when LeetCode rate-limits requests."""


class LeetCodeUserNotFoundError(ValueError):
    """Raised when the requested LeetCode username does not exist."""


def get_leetcode_stats(username: str) -> dict[str, int | str]:
    cleaned = username.strip()

    if not cleaned or not USERNAME_REGEX.match(cleaned):
        raise LeetCodeUserNotFoundError(
            "Invalid LeetCode username format."
        )

    payload = {
        "query": LEETCODE_QUERY,
        "variables": {
            "username": cleaned,
        },
    }

    try:
        response = httpx.post(
            LEETCODE_URL,
            json=payload,
            headers=LEETCODE_HEADERS,
            timeout=15.0,
        )

        if response.status_code == 429:
            raise LeetCodeRateLimitError(
                "LeetCode is currently rate-limiting requests. Please try again in a minute."
            )

        response.raise_for_status()
        result = response.json()

    except LeetCodeRateLimitError:
        raise

    except httpx.TimeoutException as exc:
        raise LeetCodeServiceError(
            "Timed out while contacting LeetCode. Please try again shortly."
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise LeetCodeServiceError(
            f"LeetCode returned HTTP {exc.response.status_code}. Please try again later."
        ) from exc

    except httpx.HTTPError as exc:
        raise LeetCodeServiceError(
            "Unable to reach LeetCode right now. Check your network and try again."
        ) from exc

    except ValueError as exc:
        raise LeetCodeServiceError(
            "Received an invalid response from LeetCode."
        ) from exc

    if not isinstance(result, dict):
        raise LeetCodeServiceError(
            "Unexpected response format from LeetCode."
        )

    if result.get("errors"):
        error_messages = [
            str(err.get("message", ""))
            for err in result.get("errors", [])
            if isinstance(err, dict)
        ]
        if any("not exist" in msg.lower() or "not found" in msg.lower() for msg in error_messages):
            raise LeetCodeUserNotFoundError(
                f"LeetCode user '{cleaned}' was not found."
            )
        raise LeetCodeServiceError(
            "LeetCode returned an error while fetching public profile stats."
        )

    user = (result.get("data") or {}).get("matchedUser")

    if not user:
        raise LeetCodeUserNotFoundError(
            f"LeetCode username '{cleaned}' not found. Verify spelling and public visibility."
        )

    submissions = (
        user.get("submitStats") or {}
    ).get("acSubmissionNum") or []

    stats: dict[str, int] = {}
    for item in submissions:
        if not isinstance(item, dict):
            continue
        difficulty = item.get("difficulty")
        count = item.get("count")
        if isinstance(difficulty, str) and isinstance(count, int) and count >= 0:
            stats[difficulty] = count

    required = ("All", "Easy", "Medium", "Hard")

    if not all(key in stats for key in required):
        raise LeetCodeServiceError(
            "LeetCode returned incomplete problem statistics for this profile."
        )

    canonical_username = str(user.get("username") or cleaned).strip()

    return {
        "username": canonical_username,
        "total_solved": stats["All"],
        "easy_solved": stats["Easy"],
        "medium_solved": stats["Medium"],
        "hard_solved": stats["Hard"],
    }
