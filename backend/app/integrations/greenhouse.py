"""Greenhouse Job Board public JSON API integration."""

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


class GreenhouseAdapter(JobSourceAdapter):
    """Fetches public postings from Greenhouse Job Board API endpoints."""

    source_name = "greenhouse"

    def __init__(self, board_tokens: Optional[List[str]] = None) -> None:
        self.board_tokens = [b.strip() for b in (board_tokens or []) if b.strip()]

    async def fetch_jobs(
        self,
        *,
        query: str = "",
        location: Optional[str] = None,
        remote_only: bool = False,
        limit: int = 25,
    ) -> List[NormalizedJob]:
        if not self.board_tokens:
            return []
        settings = get_settings()
        q_lower = query.lower().strip()
        loc_lower = (location or "").lower().strip()
        results: List[NormalizedJob] = []

        async with httpx.AsyncClient(timeout=settings.JOB_FETCH_TIMEOUT_SECONDS) as client:
            for token in self.board_tokens:
                if len(results) >= limit:
                    break
                api_url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
                resp = await client.get(api_url, params={"content": "true"})
                resp.raise_for_status()
                payload = resp.json()

                for item in payload.get("jobs") or []:
                    if len(results) >= limit:
                        break
                    title = (item.get("title") or "").strip()
                    loc_obj = item.get("location") or {}
                    loc_name = (loc_obj.get("name") or "").strip()
                    desc = strip_html(item.get("content") or "")
                    url = (item.get("absolute_url") or "").strip()
                    if not title or not url:
                        continue

                    is_remote = "remote" in loc_name.lower() or "remote" in title.lower()
                    if remote_only and not is_remote:
                        continue
                    if q_lower and q_lower not in title.lower() and q_lower not in desc.lower():
                        continue
                    if loc_lower and loc_lower not in loc_name.lower():
                        continue

                    updated_str = item.get("updated_at")
                    posted_at = None
                    if updated_str:
                        try:
                            posted_at = datetime.fromisoformat(updated_str.replace("Z", "+00:00"))
                            if posted_at.tzinfo is None:
                                posted_at = posted_at.replace(tzinfo=timezone.utc)
                        except ValueError:
                            posted_at = None

                    results.append(
                        NormalizedJob(
                            external_id=str(item.get("id") or url),
                            source=self.source_name,
                            title=title,
                            company_name=token.replace("-", " ").title(),
                            description=desc,
                            application_url=url,
                            location=loc_name or None,
                            country=infer_country_from_location(loc_name),
                            remote_eligible=is_remote,
                            remote_type="remote" if is_remote else "unknown",
                            posted_at=posted_at,
                            skills=extract_basic_skills(f"{title} {desc}"),
                            international_applicants_explicit=detect_international_explicit(desc),
                            raw_payload={"board": token, "id": item.get("id")},
                        )
                    )
        return results
