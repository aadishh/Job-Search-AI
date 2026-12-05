"""Celery application configuration and Beat schedule (compatible with Redis and Aiven Valkey TLS)."""

from typing import Any, Dict

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "job_search_agent",
    broker=settings.effective_celery_broker_url,
    backend=settings.effective_celery_result_backend,
    include=["app.tasks.jobs_tasks"],
)

_conf: Dict[str, Any] = {
    "task_serializer": "json",
    "accept_content": ["json"],
    "result_serializer": "json",
    "timezone": "UTC",
    "enable_utc": True,
    "task_acks_late": True,
    "worker_prefetch_multiplier": 1,
    "task_reject_on_worker_lost": True,
    "beat_schedule": {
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
}

_ssl_opts = settings.build_celery_ssl_options()
if _ssl_opts is not None:
    _conf["broker_use_ssl"] = _ssl_opts
    _conf["redis_backend_use_ssl"] = _ssl_opts

celery_app.conf.update(_conf)
