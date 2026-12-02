"""Celery application configuration and Beat schedule."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "job_search_agent",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.jobs_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    beat_schedule={
        "periodic-job-discovery": {
            "task": "app.tasks.jobs_tasks.scheduled_job_discovery_task",
            "schedule": crontab(minute=0, hour="*/6"),
        },
        "periodic-job-analysis": {
            "task": "app.tasks.jobs_tasks.analyze_pending_jobs_task",
            "schedule": crontab(minute=15, hour="*/1"),
        },
        "daily-application-reminders": {
            "task": "app.tasks.jobs_tasks.application_followup_reminders_task",
            "schedule": crontab(minute=0, hour=9),
        },
    },
)
