"""Job Analysis Agent wrapping JobAnalysisService with batch support."""

import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.job import Job
from app.schemas.ai import JobAnalysisSchema
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.job_analysis_service import JobAnalysisService

logger = get_logger(__name__)


class JobAnalysisAgent:
    """Agent responsible for structured analysis of pending job listings."""

    def __init__(self, gemini_service: GeminiService) -> None:
        self.service = JobAnalysisService(gemini_service)

    async def analyze_one(
        self,
        job: Job,
        db: AsyncSession,
        user_id: Optional[uuid.UUID] = None,
    ) -> JobAnalysisSchema:
        return await self.service.analyze_job(job, db, user_id=user_id)

    async def analyze_pending_jobs(
        self,
        db: AsyncSession,
        limit: int = 20,
        user_id: Optional[uuid.UUID] = None,
    ) -> int:
        res = await db.execute(
            select(Job)
            .where(Job.analysis_status == "pending")
            .order_by(Job.discovered_at.desc())
            .limit(limit)
        )
        jobs: List[Job] = list(res.scalars().all())
        analyzed_count = 0
        for job in jobs:
            try:
                await self.service.analyze_job(job, db, user_id=user_id)
                analyzed_count += 1
            except GeminiServiceError as exc:
                job.analysis_status = "failed"
                await db.commit()
                logger.warning(
                    "Job analysis failed",
                    extra={"meta": {"job_id": str(job.id), "error": str(exc)}},
                )
        return analyzed_count
