"""Remotive public remote jobs API integration."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings
from app.integrations.base import (
    JobSourceAdapter,
    NormalizedJob,
    detect_international_explicit,
    extract_basic_skills,
    infer_country_from_location,
    strip_html,
)

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"


def _parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


class RemotiveAdapter(JobSourceAdapter):
    """Fetches remote job listings from the official Remotive public API."""

    source_name = "remotive"

    async def fetch_jobs(
        self,
        *,
        query: str = "",
        location: Optional[str] = None,
        remote_only: bool = False,
        limit: int = 25,
    ) -> List[NormalizedJob]:
        settings = get_settings()
        params: Dict[str, Any] = {"limit": min(limit, 100)}
        if query:
            params["search"] = query

        async with httpx.AsyncClient(timeout=settings.JOB_FETCH_TIMEOUT_SECONDS) as client:
            resp = await client.get(REMOTIVE_API_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()

        jobs_raw = payload.get("jobs") or []
        results: List[NormalizedJob] = []
        for item in jobs_raw[:limit]:
            loc = item.get("candidate_required_location") or "Remote"
            if location and location.lower() not in loc.lower() and "anywhere" not in loc.lower():
                continue
            desc = strip_html(item.get("description") or "")
            title = (item.get("title") or "").strip()
            company = (item.get("company_name") or "Unknown").strip()
            url = (item.get("url") or "").strip()
            if not title or not url:
                continue

            tags = [str(t).strip().lower() for t in (item.get("tags") or []) if str(t).strip()]
            skills = sorted(set(tags + extract_basic_skills(f"{title} {desc}")))
            results.append(
                NormalizedJob(
                    external_id=str(item.get("id") or url),
                    source=self.source_name,
                    title=title,
                    company_name=company,
                    description=desc,
                    application_url=url,
                    location=loc,
                    country=infer_country_from_location(loc),
                    remote_eligible=True,
                    remote_type="remote",
                    salary_text=item.get("salary") or None,
                    employment_type=item.get("job_type") or None,
                    posted_at=_parse_dt(item.get("publication_date")),
                    skills=skills,
                    international_applicants_explicit=detect_international_explicit(f"{loc} {desc}"),
                    raw_payload={"id": item.get("id"), "category": item.get("category")},
                )
            )
        return results
