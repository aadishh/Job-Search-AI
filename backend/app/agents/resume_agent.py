"""Resume Customization Agent."""

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job
from app.models.resume import Resume, ResumeVersion
from app.models.user import User
from app.services.gemini_service import GeminiService
from app.services.resume_customizer import ResumeCustomizerService


class ResumeAgent:
    """Agent coordinating fact-preserving resume tailoring for target jobs."""

    def __init__(self, gemini_service: GeminiService) -> None:
        self.customizer = ResumeCustomizerService(gemini_service)

    async def customize(
        self,
        *,
        user: User,
        resume: Resume,
        job: Job,
        db: AsyncSession,
        custom_title: Optional[str] = None,
    ) -> ResumeVersion:
        return await self.customizer.customize_for_job(
            user=user,
            resume=resume,
            job=job,
            db=db,
            custom_title=custom_title,
        )
