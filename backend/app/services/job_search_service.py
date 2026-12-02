"""Job discovery orchestration, normalization persistence, deduplication, and search."""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.integrations.arbeitnow import ArbeitnowAdapter
from app.integrations.base import JobSourceAdapter, NormalizedJob
from app.integrations.greenhouse import GreenhouseAdapter
from app.integrations.lever import LeverAdapter
from app.integrations.remotive import RemotiveAdapter
from app.integrations.rss import RssFeedAdapter
from app.models.job import Job, JobSkill
from app.schemas.job import JobDiscoverRequest, JobDiscoverResponse

logger = get_logger(__name__)


class JobSearchService:
    """Service for discovering, deduplicating, storing, and searching jobs."""

    def _build_adapters(self, req: JobDiscoverRequest) -> List[JobSourceAdapter]:
        adapters: List[JobSourceAdapter] = []
        for src in req.sources:
            if src == "remotive":
                adapters.append(RemotiveAdapter())
            elif src == "arbeitnow":
                adapters.append(ArbeitnowAdapter())
            elif src == "greenhouse" and req.greenhouse_boards:
                adapters.append(GreenhouseAdapter(req.greenhouse_boards))
            elif src == "lever" and req.lever_sites:
                adapters.append(LeverAdapter(req.lever_sites))
            elif src == "rss" and req.rss_feeds:
                adapters.append(RssFeedAdapter(req.rss_feeds))
        return adapters

    async def discover_and_store(
        self,
        req: JobDiscoverRequest,
        db: AsyncSession,
    ) -> Tuple[JobDiscoverResponse, List[Job]]:
        """Fetch jobs from configured permitted sources, deduplicate, and store new jobs."""
        adapters = self._build_adapters(req)
        if not adapters:
            return (
                JobDiscoverResponse(
                    fetched_count=0,
                    created_count=0,
                    duplicate_count=0,
                    sources_queried=[],
                    errors={},
                ),
                [],
            )

        async def _run_adapter(adapter: JobSourceAdapter) -> Tuple[str, List[NormalizedJob], Optional[str]]:
            try:
                jobs = await adapter.fetch_jobs(
                    query=req.query,
                    location=req.location or req.country,
                    remote_only=req.remote_only,
                    limit=req.limit_per_source,
                )
                return adapter.source_name, jobs, None
            except Exception as exc:
                logger.warning(
                    "Job source fetch failed",
                    extra={"meta": {"source": adapter.source_name, "error": str(exc)}},
                )
                return adapter.source_name, [], str(exc)

        results = await asyncio.gather(*[_run_adapter(a) for a in adapters])

        sources_queried: List[str] = []
        errors: Dict[str, str] = {}
        all_normalized: List[NormalizedJob] = []

        for source_name, items, err in results:
            sources_queried.append(source_name)
            if err:
                errors[source_name] = err
            else:
                all_normalized.extend(items)

        # In-batch deduplication
        unique_by_hash: Dict[str, NormalizedJob] = {}
        batch_duplicates = 0
        for item in all_normalized:
            h = item.dedup_hash
            if h in unique_by_hash:
                batch_duplicates += 1
            else:
                unique_by_hash[h] = item

        hashes = list(unique_by_hash.keys())
        existing_hashes = set()
        if hashes:
            res = await db.execute(select(Job.dedup_hash).where(Job.dedup_hash.in_(hashes)))
            existing_hashes = {row[0] for row in res.all()}

        created_jobs: List[Job] = []
        db_duplicates = 0

        for h, item in unique_by_hash.items():
            if h in existing_hashes:
                db_duplicates += 1
                continue
            job = Job(
                external_id=item.external_id[:255],
                source=item.source,
                dedup_hash=h,
                title=item.title[:300],
                company_name=item.company_name[:200],
                description=item.description,
                experience_level=item.experience_level,
                location=item.location[:250] if item.location else None,
                country=item.country[:120] if item.country else None,
                remote_eligible=item.remote_eligible,
                remote_type=item.remote_type,
                salary_min=item.salary_min,
                salary_max=item.salary_max,
                salary_currency=item.salary_currency,
                salary_text=item.salary_text[:200] if item.salary_text else None,
                employment_type=item.employment_type[:80] if item.employment_type else None,
                application_url=item.application_url[:1000],
                international_applicants_explicit=item.international_applicants_explicit,
                visa_sponsorship_stated=item.visa_sponsorship_stated,
                posted_at=item.posted_at,
                raw_payload=item.raw_payload,
            )
            db.add(job)
            await db.flush()

            seen_skills = set()
            for skill_name in item.skills:
                s_clean = skill_name.strip().lower()[:120]
                if s_clean and s_clean not in seen_skills:
                    seen_skills.add(s_clean)
                    db.add(
                        JobSkill(
                            job_id=job.id,
                            name=s_clean,
                            requirement_type="keyword",
                        )
                    )
            created_jobs.append(job)

        await db.commit()
        for j in created_jobs:
            await db.refresh(j)

        summary = JobDiscoverResponse(
            fetched_count=len(all_normalized),
            created_count=len(created_jobs),
            duplicate_count=batch_duplicates + db_duplicates,
            sources_queried=sources_queried,
            errors=errors,
        )
        return summary, created_jobs

    async def search_jobs(
        self,
        db: AsyncSession,
        *,
        query: Optional[str] = None,
        country: Optional[str] = None,
        location: Optional[str] = None,
        remote_only: bool = False,
        experience_level: Optional[str] = None,
        salary_min: Optional[int] = None,
        posted_days: Optional[int] = None,
        tech_stack: Optional[List[str]] = None,
        source: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Job], int]:
        """Search and filter stored jobs with pagination."""
        stmt = select(Job).options(selectinload(Job.skills))
        count_stmt = select(func.count(Job.id))

        filters = []
        if query:
            like_q = f"%{query.strip()}%"
            filters.append(
                or_(
                    Job.title.ilike(like_q),
                    Job.company_name.ilike(like_q),
                    Job.description.ilike(like_q),
                )
            )
        if country:
            like_c = f"%{country.strip()}%"
            filters.append(or_(Job.country.ilike(like_c), Job.location.ilike(like_c)))
        if location:
            filters.append(Job.location.ilike(f"%{location.strip()}%"))
        if remote_only:
            filters.append(Job.remote_eligible.is_(True))
        if experience_level:
            filters.append(Job.experience_level.ilike(f"%{experience_level.strip()}%"))
        if salary_min is not None:
            filters.append(or_(Job.salary_max >= salary_min, Job.salary_min >= salary_min))
        if posted_days is not None and posted_days > 0:
            cutoff = datetime.now(timezone.utc) - timedelta(days=posted_days)
            filters.append(or_(Job.posted_at >= cutoff, Job.discovered_at >= cutoff))
        if source:
            filters.append(Job.source == source.strip().lower())
        if tech_stack:
            for tech in tech_stack:
                t_clean = tech.strip().lower()
                if t_clean:
                    filters.append(
                        or_(
                            Job.skills.any(JobSkill.name.ilike(f"%{t_clean}%")),
                            Job.description.ilike(f"%{t_clean}%"),
                        )
                    )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total_res = await db.execute(count_stmt)
        total = int(total_res.scalar_one() or 0)

        offset = max(0, (page - 1) * page_size)
        stmt = (
            stmt.order_by(Job.posted_at.desc().nullslast(), Job.discovered_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items_res = await db.execute(stmt)
        items = list(items_res.scalars().unique().all())
        return items, total
