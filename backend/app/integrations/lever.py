"""Lever public postings API integration."""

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


class LeverAdapter(JobSourceAdapter):
    """Fetches public job postings from Lever's public postings API."""

    source_name = "lever"

    def __init__(self, sites: Optional[List[str]] = None) -> None:
        self.sites = [s.strip() for s in (sites or []) if s.strip()]

    async def fetch_jobs(
        self,
        *,
        query: str = "",
        location: Optional[str] = None,
        remote_only: bool = False,
        limit: int = 25,
    ) -> List[NormalizedJob]:
        if not self.sites:
            return []
        settings = get_settings()
        q_lower = query.lower().strip()
        loc_lower = (location or "").lower().strip()
        results: List[NormalizedJob] = []

        async with httpx.AsyncClient(timeout=settings.JOB_FETCH_TIMEOUT_SECONDS) as client:
            for site in self.sites:
                if len(results) >= limit:
                    break
                api_url = f"https://api.lever.co/v0/postings/{site}"
                resp = await client.get(api_url, params={"mode": "json"})
                resp.raise_for_status()
                items = resp.json() or []

                for item in items:
                    if len(results) >= limit:
                        break
                    title = (item.get("text") or "").strip()
                    categories = item.get("categories") or {}
                    loc_name = (categories.get("location") or "").strip()
                    workplace = (item.get("workplaceType") or "").lower()
                    desc = strip_html(
                        item.get("descriptionPlain") or item.get("description") or ""
                    )
                    url = (item.get("hostedUrl") or item.get("applyUrl") or "").strip()
                    if not title or not url:
                        continue

                    is_remote = workplace == "remote" or "remote" in loc_name.lower()
                    if remote_only and not is_remote:
                        continue
                    if q_lower and q_lower not in title.lower() and q_lower not in desc.lower():
                        continue
                    if loc_lower and loc_lower not in loc_name.lower():
                        continue

                    created_ms = item.get("createdAt")
                    posted_at = (
                        datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
                        if isinstance(created_ms, (int, float))
                        else None
                    )
                    remote_type = (
                        "remote"
                        if workplace == "remote"
                        else "hybrid"
                        if workplace == "hybrid"
                        else "onsite"
                        if workplace == "onsite"
                        else ("remote" if is_remote else "unknown")
                    )

                    results.append(
                        NormalizedJob(
                            external_id=str(item.get("id") or url),
                            source=self.source_name,
                            title=title,
                            company_name=site.replace("-", " ").title(),
                            description=desc,
                            application_url=url,
                            location=loc_name or None,
                            country=infer_country_from_location(loc_name),
                            remote_eligible=is_remote,
                            remote_type=remote_type,
                            employment_type=categories.get("commitment"),
                            posted_at=posted_at,
                            skills=extract_basic_skills(f"{title} {desc}"),
                            international_applicants_explicit=detect_international_explicit(desc),
                            raw_payload={"site": site, "id": item.get("id")},
                        )
                    )
        return results
