"""Arbeitnow public job board API integration."""

from datetime import datetime, timezone
from typing import List, Optional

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

ARBEITNOW_API_URL = "https://www.arbeitnow.com/api/job-board-api"


class ArbeitnowAdapter(JobSourceAdapter):
    """Fetches permitted job listings from the public Arbeitnow API."""

    source_name = "arbeitnow"

    async def fetch_jobs(
        self,
        *,
        query: str = "",
        location: Optional[str] = None,
        remote_only: bool = False,
        limit: int = 25,
    ) -> List[NormalizedJob]:
        settings = get_settings()
        async with httpx.AsyncClient(timeout=settings.JOB_FETCH_TIMEOUT_SECONDS) as client:
            resp = await client.get(ARBEITNOW_API_URL)
            resp.raise_for_status()
            payload = resp.json()

        items = payload.get("data") or []
        results: List[NormalizedJob] = []
        q_lower = query.lower().strip()
        loc_lower = (location or "").lower().strip()

        for item in items:
            if len(results) >= limit:
                break
            title = (item.get("title") or "").strip()
            company = (item.get("company_name") or "Unknown").strip()
            desc = strip_html(item.get("description") or "")
            loc = (item.get("location") or "").strip()
            is_remote = bool(item.get("remote", False))
            url = (item.get("url") or "").strip()
            if not title or not url:
                continue
            if remote_only and not is_remote:
                continue
            if q_lower and q_lower not in title.lower() and q_lower not in desc.lower():
                continue
            if loc_lower and loc_lower not in loc.lower():
                continue

            created_ts = item.get("created_at")
            posted_at = (
                datetime.fromtimestamp(int(created_ts), tz=timezone.utc)
                if isinstance(created_ts, (int, float))
                else None
            )
            tags = [str(t).strip().lower() for t in (item.get("tags") or []) if str(t).strip()]
            skills = sorted(set(tags + extract_basic_skills(f"{title} {desc}")))
            job_types = item.get("job_types") or []

            results.append(
                NormalizedJob(
                    external_id=str(item.get("slug") or url),
                    source=self.source_name,
                    title=title,
                    company_name=company,
                    description=desc,
                    application_url=url,
                    location=loc or None,
                    country=infer_country_from_location(loc),
                    remote_eligible=is_remote,
                    remote_type="remote" if is_remote else "onsite",
                    employment_type=", ".join(job_types) if job_types else None,
                    posted_at=posted_at,
                    skills=skills,
                    international_applicants_explicit=detect_international_explicit(desc),
                    raw_payload={"slug": item.get("slug")},
                )
            )
        return results
