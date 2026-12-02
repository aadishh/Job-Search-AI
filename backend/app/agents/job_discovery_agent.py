"""Job Discovery Agent coordinating permitted external job sources."""

import time
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import AgentRun
from app.models.job import Job
from app.schemas.job import JobDiscoverRequest, JobDiscoverResponse
from app.services.job_search_service import JobSearchService


class JobDiscoveryAgent:
    """Autonomous agent that discovers, normalizes, and deduplicates jobs."""

    def __init__(self, search_service: Optional[JobSearchService] = None) -> None:
        self.search_service = search_service or JobSearchService()

    async def run(
        self,
        req: JobDiscoverRequest,
        db: AsyncSession,
        user_id: Optional[uuid.UUID] = None,
    ) -> Tuple[JobDiscoverResponse, List[Job]]:
        start = time.monotonic()
        run = AgentRun(
            user_id=user_id,
            agent_name="job_discovery_agent",
            task_type="discover_jobs",
            status="started",
            run_metadata={"sources": req.sources, "query": req.query},
        )
        db.add(run)
        await db.flush()

        try:
            summary, created = await self.search_service.discover_and_store(req, db)
            run.status = "completed"
            run.duration_ms = int((time.monotonic() - start) * 1000)
            run.completed_at = datetime.now(timezone.utc)
            run.run_metadata = {
                "sources": summary.sources_queried,
                "fetched": summary.fetched_count,
                "created": summary.created_count,
                "duplicates": summary.duplicate_count,
            }
            await db.commit()
            return summary, created
        except Exception as exc:
            run.status = "failed"
            run.error_message = str(exc)[:500]
            run.duration_ms = int((time.monotonic() - start) * 1000)
            run.completed_at = datetime.now(timezone.utc)
            await db.commit()
            raise
