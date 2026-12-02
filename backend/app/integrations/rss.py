"""Permitted public career RSS/Atom feed integration."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import List, Optional
from urllib.parse import urlparse

import feedparser
import httpx

from app.core.config import get_settings
from app.integrations.base import (
    JobSourceAdapter,
    NormalizedJob,
    detect_international_explicit,
    extract_basic_skills,
    strip_html,
)


class RssFeedAdapter(JobSourceAdapter):
    """Fetches job postings from user-configured public RSS/Atom career feeds."""

    source_name = "rss"

    def __init__(self, feed_urls: Optional[List[str]] = None) -> None:
        self.feed_urls = [u.strip() for u in (feed_urls or []) if u.strip()]

    async def fetch_jobs(
        self,
        *,
        query: str = "",
        location: Optional[str] = None,
        remote_only: bool = False,
        limit: int = 25,
    ) -> List[NormalizedJob]:
        if not self.feed_urls:
            return []
        settings = get_settings()
        q_lower = query.lower().strip()
        results: List[NormalizedJob] = []

        async with httpx.AsyncClient(timeout=settings.JOB_FETCH_TIMEOUT_SECONDS) as client:
            for feed_url in self.feed_urls:
                if len(results) >= limit:
                    break
                parsed_url = urlparse(feed_url)
                if parsed_url.scheme not in {"http", "https"}:
                    continue
                resp = await client.get(feed_url)
                resp.raise_for_status()
                feed = feedparser.parse(resp.text)
                feed_title = (getattr(feed.feed, "title", None) or parsed_url.netloc).strip()

                for entry in feed.entries:
                    if len(results) >= limit:
                        break
                    title = (getattr(entry, "title", "") or "").strip()
                    link = (getattr(entry, "link", "") or "").strip()
                    desc = strip_html(getattr(entry, "summary", "") or getattr(entry, "description", "") or "")
                    if not title or not link:
                        continue

                    is_remote = "remote" in f"{title} {desc}".lower()
                    if remote_only and not is_remote:
                        continue
                    if q_lower and q_lower not in title.lower() and q_lower not in desc.lower():
                        continue
                    if location and location.lower() not in f"{title} {desc}".lower():
                        continue

                    posted_at = None
                    if getattr(entry, "published", None):
                        try:
                            posted_at = parsedate_to_datetime(entry.published)
                            if posted_at.tzinfo is None:
                                posted_at = posted_at.replace(tzinfo=timezone.utc)
                        except (TypeError, ValueError):
                            posted_at = None

                    results.append(
                        NormalizedJob(
                            external_id=str(getattr(entry, "id", None) or link),
                            source=self.source_name,
                            title=title,
                            company_name=getattr(entry, "author", None) or feed_title,
                            description=desc,
                            application_url=link,
                            location=None,
                            remote_eligible=is_remote,
                            remote_type="remote" if is_remote else "unknown",
                            posted_at=posted_at,
                            skills=extract_basic_skills(f"{title} {desc}"),
                            international_applicants_explicit=detect_international_explicit(desc),
                            raw_payload={"feed_url": feed_url},
                        )
                    )
        return results
