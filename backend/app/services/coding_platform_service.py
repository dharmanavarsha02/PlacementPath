from dataclasses import dataclass
from urllib.parse import quote


@dataclass(frozen=True)
class CodingPlatformConfig:
    id: str
    display_name: str
    sync_mode: str
    supports_auto_sync: bool
    profile_url_template: str
    username_hint: str
    integration_note: str


CODING_PLATFORMS: dict[str, CodingPlatformConfig] = {
    "leetcode": CodingPlatformConfig(
        id="leetcode",
        display_name="LeetCode",
        sync_mode="auto_public",
        supports_auto_sync=True,
        profile_url_template="https://leetcode.com/u/{username}/",
        username_hint="Your public LeetCode handle (e.g. neetcodes)",
        integration_note=(
            "Public solved counts (Easy, Medium, Hard, Total) are retrieved via "
            "LeetCode's public GraphQL profile endpoint. Linking a username does not "
            "verify account ownership."
        ),
    ),
    "geeksforgeeks": CodingPlatformConfig(
        id="geeksforgeeks",
        display_name="GeeksforGeeks",
        sync_mode="manual",
        supports_auto_sync=False,
        profile_url_template="https://www.geeksforgeeks.org/user/{username}/",
        username_hint="Your GeeksforGeeks profile handle",
        integration_note=(
            "GeeksforGeeks does not provide an official public developer API for user "
            "problem statistics. PlacementPath links your public profile URL and lets "
            "you track solved counts and goals manually."
        ),
    ),
    "hackerrank": CodingPlatformConfig(
        id="hackerrank",
        display_name="HackerRank",
        sync_mode="manual",
        supports_auto_sync=False,
        profile_url_template="https://www.hackerrank.com/profile/{username}",
        username_hint="Your HackerRank profile handle (without @)",
        integration_note=(
            "HackerRank does not offer an official public API for personal practice "
            "counts. PlacementPath links your public profile URL and supports manual "
            "progress and goal tracking."
        ),
    ),
}


def get_platform_config(platform: str) -> CodingPlatformConfig:
    if platform not in CODING_PLATFORMS:
        raise ValueError(f"Unsupported coding platform: {platform}")
    return CODING_PLATFORMS[platform]


def build_profile_url(platform: str, username: str) -> str:
    config = get_platform_config(platform)
    safe_username = quote(username.strip(), safe="._-")
    return config.profile_url_template.format(username=safe_username)
