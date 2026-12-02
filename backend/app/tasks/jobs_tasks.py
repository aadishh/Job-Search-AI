"""Idempotent Celery background tasks for discovery, analysis, resume parsing, matching, and reminders."""

import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy import select

from app.agents.job_analysis_agent import JobAnalysisAgent
from app.agents.job_discovery_agent import JobDiscoveryAgent
from app.agents.matching_agent import MatchingAgent
from app.core.logging import get_logger
from app.database.session import AsyncSessionLocal
from app.models.application import Application, ApplicationEvent
from app.models.resume import Resume
from app.models.user import User, UserPreference
from app.schemas.job import JobDiscoverRequest
from app.services.gemini_service import GeminiServiceError, get_gemini_service
from app.services.resume_service import ResumeService
from app.tasks.celery_app import celery_app

logger = get_logger(__name__)


def _run_async(coro: Any) -> Any:
    return asyncio.run(coro)


@celery_app.task(
    name="app.tasks.jobs_tasks.scheduled_job_discovery_task",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def scheduled_job_discovery_task(self: Any) -> Dict[str, Any]:
    """Periodically fetch jobs across users' configured sources idempotently."""

    async def _exec() -> Dict[str, Any]:
        async with AsyncSessionLocal() as db:
            prefs_res = await db.execute(select(UserPreference))
            all_prefs = list(prefs_res.scalars().all())
            agent = JobDiscoveryAgent()
            total_created = 0
            total_dups = 0

            if not all_prefs:
                summary, _ = await agent.run(
                    JobDiscoverRequest(sources=["remotive", "arbeitnow"], limit_per_source=25),
                    db,
                )
                return {
                    "created": summary.created_count,
                    "duplicates": summary.duplicate_count,
                }

            for prefs in all_prefs:
                keywords = prefs.target_keywords or [""]
                for kw in keywords[:3]:
                    req = JobDiscoverRequest(
                        query=kw,
                        sources=[
                            s
                            for s in (prefs.preferred_sources or ["remotive", "arbeitnow"])
                            if s in {"remotive", "arbeitnow", "greenhouse", "lever", "rss"}
                        ]
                        or ["remotive", "arbeitnow"],
                        greenhouse_boards=prefs.greenhouse_boards or [],
                        lever_sites=prefs.lever_sites or [],
                        rss_feeds=prefs.rss_feeds or [],
                        limit_per_source=25,
                    )
                    summary, _ = await agent.run(req, db, user_id=prefs.user_id)
                    total_created += summary.created_count
                    total_dups += summary.duplicate_count

            return {"created": total_created, "duplicates": total_dups}

    try:
        return _run_async(_exec())
    except Exception as exc:
        logger.warning("Scheduled discovery failed", extra={"meta": {"error": str(exc)}})
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.tasks.jobs_tasks.analyze_pending_jobs_task",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
)
def analyze_pending_jobs_task(self: Any, limit: int = 20) -> Dict[str, int]:
    """Analyze pending jobs with Gemini in bounded batches."""

    async def _exec() -> Dict[str, int]:
        async with AsyncSessionLocal() as db:
            agent = JobAnalysisAgent(get_gemini_service())
            count = await agent.analyze_pending_jobs(db, limit=limit)
            return {"analyzed": count}

    return _run_async(_exec())


@celery_app.task(
    name="app.tasks.jobs_tasks.parse_resume_task",
    bind=True,
    max_retries=2,
    default_retry_delay=30,
)
def parse_resume_task(self: Any, resume_id: str, user_id: str) -> Dict[str, str]:
    """Idempotently parse an uploaded resume using Gemini."""

    async def _exec() -> Dict[str, str]:
        async with AsyncSessionLocal() as db:
            res = await db.execute(
                select(Resume).where(
                    Resume.id == uuid.UUID(resume_id),
                    Resume.user_id == uuid.UUID(user_id),
                )
            )
            resume = res.scalar_one_or_none()
            if resume is None:
                return {"status": "not_found"}
            if resume.parse_status == "completed" and resume.parsed_data:
                return {"status": "already_parsed"}

            svc = ResumeService(get_gemini_service())
            try:
                parsed = await svc.parse_resume_text(resume.raw_text, resume.user_id, db)
                resume.parsed_data = parsed.model_dump()
                resume.parse_status = "completed"
                resume.parse_error = None
                await db.commit()
                return {"status": "completed"}
            except GeminiServiceError as exc:
                resume.parse_status = "failed"
                resume.parse_error = str(exc)
                await db.commit()
                return {"status": "failed"}

    return _run_async(_exec())


@celery_app.task(name="app.tasks.jobs_tasks.match_user_jobs_task")
def match_user_jobs_task(user_id: str, limit: int = 25) -> Dict[str, int]:
    """Run hybrid job matching asynchronously for a user."""

    async def _exec() -> Dict[str, int]:
        async with AsyncSessionLocal() as db:
            res = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
            user = res.scalar_one_or_none()
            if user is None:
                return {"matched": 0}
            agent = MatchingAgent(get_gemini_service())
            matches = await agent.match_recent_jobs(user=user, db=db, limit=limit)
            return {"matched": len(matches)}

    return _run_async(_exec())


@celery_app.task(name="app.tasks.jobs_tasks.application_followup_reminders_task")
def application_followup_reminders_task() -> Dict[str, int]:
    """Check submitted applications due for follow-up and create idempotent reminder events."""

    async def _exec() -> Dict[str, int]:
        async with AsyncSessionLocal() as db:
            now = datetime.now(timezone.utc)
            soon = now + timedelta(days=1)
            res = await db.execute(
                select(Application).where(
                    Application.status.in_(["submitted", "interview"]),
                    Application.follow_up_date.is_not(None),
                    Application.follow_up_date <= soon,
                )
            )
            apps: List[Application] = list(res.scalars().all())
            reminders_created = 0
            for app_obj in apps:
                existing_ev = await db.execute(
                    select(ApplicationEvent).where(
                        ApplicationEvent.application_id == app_obj.id,
                        ApplicationEvent.event_type == "followup_reminder_due",
                        ApplicationEvent.created_at >= now - timedelta(days=1),
                    )
                )
                if existing_ev.scalar_one_or_none() is None:
                    db.add(
                        ApplicationEvent(
                            user_id=app_obj.user_id,
                            application_id=app_obj.id,
                            event_type="followup_reminder_due",
                            details={"follow_up_date": app_obj.follow_up_date.isoformat()},
                        )
                    )
                    reminders_created += 1
            await db.commit()
            return {"reminders_created": reminders_created}

    return _run_async(_exec())
