"""Main dashboard metrics and recommended next actions routes."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.application import Application
from app.models.job import Job, JobMatch, SavedJob
from app.models.resume import Resume
from app.models.user import User, UserPreference, UserProfile
from app.schemas.application import DashboardSummaryResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardSummaryResponse:
    """Aggregate live metrics, recent matches, and recommended next actions for the user."""
    total_jobs = int((await db.execute(select(func.count(Job.id)))).scalar_one() or 0)

    prefs_res = await db.execute(
        select(UserPreference).where(UserPreference.user_id == current_user.id)
    )
    prefs = prefs_res.scalar_one_or_none()
    threshold = prefs.min_match_threshold if prefs else 60.0

    high_matches = int(
        (
            await db.execute(
                select(func.count(JobMatch.id)).where(
                    JobMatch.user_id == current_user.id,
                    JobMatch.overall_score >= threshold,
                )
            )
        ).scalar_one()
        or 0
    )

    saved_count = int(
        (
            await db.execute(
                select(func.count(SavedJob.id)).where(SavedJob.user_id == current_user.id)
            )
        ).scalar_one()
        or 0
    )

    apps_res = await db.execute(
        select(Application.status).where(Application.user_id == current_user.id)
    )
    statuses = [row[0] for row in apps_res.all()]
    submitted_count = sum(
        1 for s in statuses if s in {"submitted", "interview", "offer", "rejected"}
    )
    interviews = sum(1 for s in statuses if s == "interview")
    offers = sum(1 for s in statuses if s == "offer")
    rejections = sum(1 for s in statuses if s == "rejected")
    response_rate = (
        round(((interviews + offers + rejections) / submitted_count) * 100.0, 1)
        if submitted_count > 0
        else 0.0
    )

    recent_res = await db.execute(
        select(JobMatch, Job)
        .join(Job, JobMatch.job_id == Job.id)
        .where(JobMatch.user_id == current_user.id)
        .order_by(JobMatch.overall_score.desc(), JobMatch.computed_at.desc())
        .limit(5)
    )
    recent_matches = [
        {
            "job_id": str(job.id),
            "title": job.title,
            "company_name": job.company_name,
            "location": job.location,
            "remote_eligible": job.remote_eligible,
            "overall_score": match.overall_score,
            "matching_skills": match.matching_skills[:5],
            "missing_skills": match.missing_skills[:5],
        }
        for match, job in recent_res.all()
    ]

    # Recommended next actions based on actual user state
    actions = []
    resume_count = int(
        (
            await db.execute(
                select(func.count(Resume.id)).where(Resume.user_id == current_user.id)
            )
        ).scalar_one()
        or 0
    )
    prof_res = await db.execute(select(UserProfile).where(UserProfile.user_id == current_user.id))
    profile = prof_res.scalar_one_or_none()

    if resume_count == 0:
        actions.append("Upload your primary PDF or DOCX resume to unlock AI parsing and matching.")
    if profile and not profile.current_job_title:
        actions.append("Complete your career profile (current role, location, and salary preferences).")
    if total_jobs == 0:
        actions.append("Run Job Discovery to fetch live opportunities from Remotive, Arbeitnow, Greenhouse, or Lever.")
    elif high_matches == 0:
        actions.append("Run AI Job Matching against discovered jobs to identify top opportunities.")
    awaiting = sum(1 for s in statuses if s == "awaiting_approval")
    if awaiting > 0:
        actions.append(f"Review and approve {awaiting} prepared job application(s) awaiting your confirmation.")
    if not actions:
        actions.append("Customize your resume and cover letter for your highest-matching saved jobs.")

    return DashboardSummaryResponse(
        total_jobs_discovered=total_jobs,
        high_match_jobs=high_matches,
        saved_jobs=saved_count,
        applications_submitted=submitted_count,
        interviews=interviews,
        offers=offers,
        rejections=rejections,
        response_rate_percent=response_rate,
        recent_matches=recent_matches,
        recommended_actions=actions,
    )
