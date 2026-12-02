"""AI Job Matching Agent coordinating batch and single-job scoring."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job, JobMatch
from app.models.resume import Resume
from app.models.user import User
from app.services.gemini_service import GeminiService
from app.services.job_matching_service import JobMatchingService


class MatchingAgent:
    """Agent that evaluates candidate-job compatibility using hybrid scoring."""

    def __init__(self, gemini_service: GeminiService) -> None:
        self.service = JobMatchingService(gemini_service)

    async def match_job(
        self,
        user: User,
        job: Job,
        db: AsyncSession,
        resume: Optional[Resume] = None,
        use_gemini: bool = True,
    ) -> JobMatch:
        return await self.service.match_user_to_job(
            user=user,
            job=job,
            db=db,
            resume=resume,
            use_gemini=use_gemini,
        )

    async def match_recent_jobs(
        self,
        user: User,
        db: AsyncSession,
        limit: int = 20,
        use_gemini: bool = True,
    ) -> List[JobMatch]:
        jobs_res = await db.execute(
            select(Job).order_by(Job.discovered_at.desc()).limit(limit)
        )
        matches: List[JobMatch] = []
        for job in jobs_res.scalars().all():
            match = await self.service.match_user_to_job(
                user=user,
                job=job,
                db=db,
                use_gemini=use_gemini,
            )
            matches.append(match)
        return matches
