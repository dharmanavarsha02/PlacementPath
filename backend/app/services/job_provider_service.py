from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import os
import re
from typing import Protocol

import httpx

from app.schemas.job_opportunity import JobProviderInfo
from app.services.resume_analyzer_service import extract_skills_from_text


@dataclass(frozen=True)
class NormalizedJobListing:
    external_id: str
    title: str
    company_name: str
    location: str
    country: str
    opportunity_type: str
    experience_level: str
    work_mode: str
    compensation_text: str | None
    required_skills: list[str]
    description: str | None
    apply_url: str
    source_name: str
    source_url: str
    posted_at: datetime | None


class JobProviderError(RuntimeError):
    """Raised when an authorized external job feed fails."""


class JobFeedProvider(Protocol):
    id: str
    name: str
    attribution_url: str

    def fetch_listings(self, limit: int = 20) -> list[NormalizedJobListing]: ...


SENIOR_EXCLUDE_RE = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|director|manager|head of|vp|architect|10\+|8\+|7\+|5\+ years)\b",
    re.IGNORECASE,
)

ENTRY_INCLUDE_RE = re.compile(
    r"\b(intern|internship|fresher|junior|jr\.?|entry|graduate|trainee|associate|sde[- ]?1|software developer|software engineer|full[- ]?stack|backend|frontend|python|java|react|data analyst)\b",
    re.IGNORECASE,
)

HTML_TAG_RE = re.compile(r"<[^>]+>")


def _clean_html(raw: str | None, max_len: int = 1200) -> str | None:
    if not raw:
        return None
    text = HTML_TAG_RE.sub(" ", raw)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len] if text else None


def _classify_opportunity(title: str, job_type: str = "") -> tuple[str, str]:
    combined = f"{title} {job_type}".lower()
    if "intern" in combined:
        return "Internship", "Internship"
    if "apprentice" in combined:
        return "Apprenticeship", "Fresher"
    if any(kw in combined for kw in ("fresher", "graduate", "trainee", "campus")):
        return "Full-Time", "Fresher"
    if any(kw in combined for kw in ("junior", "jr", "entry", "associate", "sde-1", "sde 1")):
        return "Full-Time", "Entry-Level (0-2 yrs)"
    return "Full-Time", "Junior"


def _infer_work_mode(location: str, remote_flag: bool = False) -> str:
    loc_lower = location.lower()
    if remote_flag or "remote" in loc_lower or "worldwide" in loc_lower or "anywhere" in loc_lower:
        return "Remote"
    if "hybrid" in loc_lower:
        return "Hybrid"
    return "On-site"


def _is_india_or_worldwide(location: str) -> tuple[bool, str]:
    loc = location.lower()
    if any(
        city in loc
        for city in (
            "india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai",
            "chennai", "delhi", "noida", "gurgaon", "gurugram", "kolkata", "apac",
        )
    ):
        return True, "India"
    if any(kw in loc for kw in ("worldwide", "anywhere", "global", "remote")):
        return True, "Worldwide / India-eligible"
    return False, "International"


def _parse_iso_datetime(value: str | int | float | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc)
        except (ValueError, OSError):
            return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


class RemotivePublicProvider:
    """Permitted public Remotive Jobs API (https://remotive.com/api/remote-jobs)."""

    id = "remotive_public"
    name = "Remotive Public API"
    attribution_url = "https://remotive.com"

    def fetch_listings(self, limit: int = 20) -> list[NormalizedJobListing]:
        try:
            response = httpx.get(
                "https://remotive.com/api/remote-jobs",
                params={"category": "software-dev", "limit": 60},
                headers={"User-Agent": "PlacementPath/1.1 (Student Career Platform)"},
                timeout=15.0,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise JobProviderError("Unable to fetch listings from Remotive Public API.") from exc

        jobs = payload.get("jobs") or []
        results: list[NormalizedJobListing] = []

        for raw in jobs:
            if not isinstance(raw, dict):
                continue
            title = str(raw.get("title") or "").strip()
            company = str(raw.get("company_name") or "").strip()
            apply_url = str(raw.get("url") or "").strip()
            if not title or not company or not apply_url.startswith(("http://", "https://")):
                continue

            if SENIOR_EXCLUDE_RE.search(title):
                continue
            if not ENTRY_INCLUDE_RE.search(title):
                continue

            location = str(raw.get("candidate_required_location") or "Worldwide").strip()
            eligible, country = _is_india_or_worldwide(location)
            if not eligible:
                continue

            description = _clean_html(raw.get("description"))
            tags = [str(t).strip() for t in (raw.get("tags") or []) if str(t).strip()]
            combined_text = f"{title} {' '.join(tags)} {description or ''}"
            extracted = extract_skills_from_text(combined_text)

            opp_type, exp_level = _classify_opportunity(title, str(raw.get("job_type") or ""))
            salary = str(raw.get("salary") or "").strip() or None

            results.append(
                NormalizedJobListing(
                    external_id=str(raw.get("id") or apply_url),
                    title=title[:250],
                    company_name=company[:200],
                    location=location[:200],
                    country=country,
                    opportunity_type=opp_type,
                    experience_level=exp_level,
                    work_mode="Remote",
                    compensation_text=salary[:150] if salary else None,
                    required_skills=extracted[:12],
                    description=description,
                    apply_url=apply_url[:2048],
                    source_name=self.name,
                    source_url=self.attribution_url,
                    posted_at=_parse_iso_datetime(raw.get("publication_date")),
                )
            )
            if len(results) >= limit:
                break

        return results


class ArbeitnowPublicProvider:
    """Permitted public Arbeitnow Job Board API."""

    id = "arbeitnow_public"
    name = "Arbeitnow Public API"
    attribution_url = "https://www.arbeitnow.com"

    def fetch_listings(self, limit: int = 15) -> list[NormalizedJobListing]:
        try:
            response = httpx.get(
                "https://www.arbeitnow.com/api/job-board-api",
                headers={"User-Agent": "PlacementPath/1.1 (Student Career Platform)"},
                timeout=15.0,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise JobProviderError("Unable to fetch listings from Arbeitnow Public API.") from exc

        items = payload.get("data") or []
        results: list[NormalizedJobListing] = []

        for raw in items:
            if not isinstance(raw, dict):
                continue
            title = str(raw.get("title") or "").strip()
            company = str(raw.get("company_name") or "").strip()
            apply_url = str(raw.get("url") or "").strip()
            if not title or not company or not apply_url.startswith(("http://", "https://")):
                continue
            if SENIOR_EXCLUDE_RE.search(title):
                continue
            if not ENTRY_INCLUDE_RE.search(title):
                continue

            is_remote = bool(raw.get("remote"))
            location = str(raw.get("location") or ("Remote" if is_remote else "")).strip()
            eligible, country = _is_india_or_worldwide(f"{location} {'remote' if is_remote else ''}")
            if not eligible:
                continue

            description = _clean_html(raw.get("description"))
            tags = [str(t).strip() for t in (raw.get("tags") or []) if str(t).strip()]
            extracted = extract_skills_from_text(f"{title} {' '.join(tags)} {description or ''}")
            opp_type, exp_level = _classify_opportunity(title, " ".join(raw.get("job_types") or []))

            results.append(
                NormalizedJobListing(
                    external_id=str(raw.get("slug") or apply_url),
                    title=title[:250],
                    company_name=company[:200],
                    location=(location or "Remote")[:200],
                    country=country,
                    opportunity_type=opp_type,
                    experience_level=exp_level,
                    work_mode=_infer_work_mode(location, remote_flag=is_remote),
                    compensation_text=None,
                    required_skills=extracted[:12],
                    description=description,
                    apply_url=apply_url[:2048],
                    source_name=self.name,
                    source_url=self.attribution_url,
                    posted_at=_parse_iso_datetime(raw.get("created_at")),
                )
            )
            if len(results) >= limit:
                break

        return results


class AdzunaIndiaProvider:
    """Official Adzuna India API (activated when ADZUNA_APP_ID & ADZUNA_APP_KEY are configured)."""

    id = "adzuna_india"
    name = "Adzuna India API"
    attribution_url = "https://www.adzuna.in"

    def __init__(self, app_id: str, app_key: str) -> None:
        self.app_id = app_id
        self.app_key = app_key

    def fetch_listings(self, limit: int = 20) -> list[NormalizedJobListing]:
        try:
            response = httpx.get(
                "https://api.adzuna.com/v1/api/jobs/in/search/1",
                params={
                    "app_id": self.app_id,
                    "app_key": self.app_key,
                    "what": "software developer intern fresher",
                    "results_per_page": min(30, max(10, limit)),
                    "content-type": "application/json",
                },
                timeout=15.0,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise JobProviderError("Unable to fetch listings from Adzuna India API.") from exc

        results: list[NormalizedJobListing] = []
        for raw in payload.get("results") or []:
            if not isinstance(raw, dict):
                continue
            title = str(raw.get("title") or "").strip()
            company = str((raw.get("company") or {}).get("display_name") or "").strip()
            apply_url = str(raw.get("redirect_url") or "").strip()
            if not title or not company or not apply_url.startswith(("http://", "https://")):
                continue
            if SENIOR_EXCLUDE_RE.search(title):
                continue

            location = str((raw.get("location") or {}).get("display_name") or "India").strip()
            description = _clean_html(raw.get("description"))
            extracted = extract_skills_from_text(f"{title} {description or ''}")
            opp_type, exp_level = _classify_opportunity(title, str(raw.get("contract_type") or ""))

            sal_min = raw.get("salary_min")
            sal_max = raw.get("salary_max")
            comp: str | None = None
            if sal_min and sal_max:
                comp = f"₹{int(sal_min):,} – ₹{int(sal_max):,}/yr"
            elif sal_min:
                comp = f"From ₹{int(sal_min):,}/yr"

            results.append(
                NormalizedJobListing(
                    external_id=str(raw.get("id") or apply_url),
                    title=title[:250],
                    company_name=company[:200],
                    location=location[:200],
                    country="India",
                    opportunity_type=opp_type,
                    experience_level=exp_level,
                    work_mode=_infer_work_mode(location),
                    compensation_text=comp,
                    required_skills=extracted[:12],
                    description=description,
                    apply_url=apply_url[:2048],
                    source_name=self.name,
                    source_url=self.attribution_url,
                    posted_at=_parse_iso_datetime(raw.get("created")),
                )
            )
            if len(results) >= limit:
                break

        return results


def get_job_providers_status() -> list[JobProviderInfo]:
    adzuna_configured = bool(
        os.getenv("ADZUNA_APP_ID", "").strip() and os.getenv("ADZUNA_APP_KEY", "").strip()
    )
    return [
        JobProviderInfo(
            id="remotive_public",
            name="Remotive Public API",
            configured=True,
            requires_credentials=False,
            attribution_url="https://remotive.com",
            status_note="Enabled (free permitted public JSON feed; filtered to entry-level/junior remote roles eligible worldwide/India).",
        ),
        JobProviderInfo(
            id="arbeitnow_public",
            name="Arbeitnow Public API",
            configured=True,
            requires_credentials=False,
            attribution_url="https://www.arbeitnow.com",
            status_note="Enabled (free permitted public JSON feed; filtered to entry-level remote roles).",
        ),
        JobProviderInfo(
            id="adzuna_india",
            name="Adzuna India API",
            configured=adzuna_configured,
            requires_credentials=True,
            attribution_url="https://developer.adzuna.com/",
            status_note=(
                "Configured and ready for India campus/fresher job listings."
                if adzuna_configured
                else "Optional: set ADZUNA_APP_ID and ADZUNA_APP_KEY in backend/.env to pull India city listings & INR ranges."
            ),
        ),
        JobProviderInfo(
            id="manual_import",
            name="Manual Official Import",
            configured=True,
            requires_credentials=False,
            attribution_url="https://localhost:5173",
            status_note="Always available: import verified campus placement cell or official company career links directly.",
        ),
    ]


def get_enabled_feed_providers() -> list[JobFeedProvider]:
    enabled_names = {
        name.strip().lower()
        for name in os.getenv(
            "JOB_FEED_PROVIDERS",
            "remotive_public,arbeitnow_public,adzuna_india",
        ).split(",")
        if name.strip()
    }
    providers: list[JobFeedProvider] = []
    if "remotive_public" in enabled_names:
        providers.append(RemotivePublicProvider())
    if "arbeitnow_public" in enabled_names:
        providers.append(ArbeitnowPublicProvider())
    if "adzuna_india" in enabled_names:
        app_id = os.getenv("ADZUNA_APP_ID", "").strip()
        app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
        if app_id and app_key:
            providers.append(AdzunaIndiaProvider(app_id=app_id, app_key=app_key))
    return providers
