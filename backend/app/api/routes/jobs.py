"""Job discovery, search, AI analysis, hybrid matching, and saved jobs routes."""

import math
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.job_analysis_agent import JobAnalysisAgent
from app.agents.job_discovery_agent import JobDiscoveryAgent
from app.agents.matching_agent import MatchingAgent
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.job import Job, JobMatch, SavedJob
from app.models.user import User, UserPreference
from app.schemas.ai import JobAnalysisSchema
from app.schemas.job import (
    JobDiscoverRequest,
    JobDiscoverResponse,
    JobListResponse,
    JobMatchResponse,
    JobResponse,
    SaveJobRequest,
    SavedJobResponse,
)
from app.services.gemini_service import GeminiServiceError, get_gemini_service
from app.services.job_search_service import JobSearchService

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("/discover", response_model=JobDiscoverResponse)
async def discover_jobs(
    payload: JobDiscoverRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobDiscoverResponse:
    """Trigger job discovery across permitted external job boards and feeds."""
    prefs_res = await db.execute(
        select(UserPreference).where(UserPreference.user_id == current_user.id)
    )
    prefs = prefs_res.scalar_one_or_none()
    if prefs:
        if not payload.greenhouse_boards and prefs.greenhouse_boards:
            payload.greenhouse_boards = prefs.greenhouse_boards
        if not payload.lever_sites and prefs.lever_sites:
            payload.lever_sites = prefs.lever_sites
        if not payload.rss_feeds and prefs.rss_feeds:
            payload.rss_feeds = prefs.rss_feeds

    agent = JobDiscoveryAgent()
    summary, _ = await agent.run(payload, db, user_id=current_user.id)
    return summary


@router.get("", response_model=JobListResponse)
async def search_jobs(
    query: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    remote_only: bool = Query(default=False),
    experience_level: Optional[str] = Query(default=None),
    salary_min: Optional[int] = Query(default=None, ge=0),
    posted_days: Optional[int] = Query(default=None, ge=1, le=365),
    tech_stack: Optional[str] = Query(default=None, description="Comma-separated tech stack"),
    source: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobListResponse:
    """Search and filter discovered jobs with pagination."""
    stack_list = [s.strip() for s in tech_stack.split(",") if s.strip()] if tech_stack else None
    service = JobSearchService()
    items, total = await service.search_jobs(
        db,
        query=query,
        country=country,
        location=location,
        remote_only=remote_only,
        experience_level=experience_level,
        salary_min=salary_min,
        posted_days=posted_days,
        tech_stack=stack_list,
        source=source,
        page=page,
        page_size=page_size,
    )
    pages = max(1, math.ceil(total / page_size)) if total else 1
    return JobListResponse(
        items=[JobResponse.model_validate(j) for j in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/matches", response_model=List[JobMatchResponse])
async def list_job_matches(
    min_score: Optional[float] = Query(default=None, ge=0, le=100),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[JobMatchResponse]:
    """List computed job matches for the authenticated user filtered by match threshold."""
    threshold = min_score
    if threshold is None:
        prefs_res = await db.execute(
            select(UserPreference).where(UserPreference.user_id == current_user.id)
        )
        prefs = prefs_res.scalar_one_or_none()
        threshold = prefs.min_match_threshold if prefs else 0.0

    matches_res = await db.execute(
        select(JobMatch)
        .where(
            JobMatch.user_id == current_user.id,
            JobMatch.overall_score >= threshold,
        )
        .order_by(JobMatch.overall_score.desc(), JobMatch.computed_at.desc())
        .limit(limit)
    )
    matches = list(matches_res.scalars().all())
    if not matches:
        return []

    job_ids = [m.job_id for m in matches]
    jobs_res = await db.execute(
        select(Job).options(selectinload(Job.skills)).where(Job.id.in_(job_ids))
    )
    jobs_by_id = {j.id: j for j in jobs_res.scalars().unique().all()}

    out: List[JobMatchResponse] = []
    for m in matches:
        item = JobMatchResponse.model_validate(m)
        job_obj = jobs_by_id.get(m.job_id)
        if job_obj:
            item.job = JobResponse.model_validate(job_obj)
        out.append(item)
    return out


@router.post("/match-batch", response_model=List[JobMatchResponse])
async def match_recent_jobs(
    limit: int = Query(default=15, ge=1, le=50),
    use_gemini: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[JobMatchResponse]:
    """Run hybrid matching for the authenticated user across recent jobs."""
    agent = MatchingAgent(get_gemini_service())
    matches = await agent.match_recent_jobs(
        user=current_user, db=db, limit=limit, use_gemini=use_gemini
    )
    return [JobMatchResponse.model_validate(m) for m in matches]


@router.get("/saved", response_model=List[SavedJobResponse])
async def list_saved_jobs(
    status_filter: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[SavedJobResponse]:
    """List saved and shortlisted jobs for the authenticated user."""
    stmt = select(SavedJob).where(SavedJob.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(SavedJob.status == status_filter)
    stmt = stmt.order_by(SavedJob.updated_at.desc())
    res = await db.execute(stmt)
    saved = list(res.scalars().all())
    if not saved:
        return []

    jobs_res = await db.execute(
        select(Job)
        .options(selectinload(Job.skills))
        .where(Job.id.in_([s.job_id for s in saved]))
    )
    jobs_by_id = {j.id: j for j in jobs_res.scalars().unique().all()}

    out: List[SavedJobResponse] = []
    for s in saved:
        item = SavedJobResponse.model_validate(s)
        if s.job_id in jobs_by_id:
            item.job = JobResponse.model_validate(jobs_by_id[s.job_id])
        out.append(item)
    return out


@router.get("/{job_id}", response_model=JobResponse)
async def get_job_details(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    """Get full details for a discovered job."""
    res = await db.execute(
        select(Job).options(selectinload(Job.skills)).where(Job.id == job_id)
    )
    job = res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return JobResponse.model_validate(job)


@router.post("/{job_id}/analyze", response_model=JobAnalysisSchema)
async def analyze_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobAnalysisSchema:
    """Analyze a job description with Gemini using prompt-injection isolation."""
    res = await db.execute(select(Job).where(Job.id == job_id))
    job = res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    agent = JobAnalysisAgent(get_gemini_service())
    try:
        return await agent.analyze_one(job, db, user_id=current_user.id)
    except GeminiServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Job analysis failed: {exc}"
        ) from exc


@router.post("/{job_id}/match", response_model=JobMatchResponse)
async def match_single_job(
    job_id: uuid.UUID,
    use_gemini: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobMatchResponse:
    """Compute or refresh the hybrid match score for a specific job."""
    res = await db.execute(
        select(Job).options(selectinload(Job.skills)).where(Job.id == job_id)
    )
    job = res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    agent = MatchingAgent(get_gemini_service())
    match = await agent.match_job(current_user, job, db, use_gemini=use_gemini)
    out = JobMatchResponse.model_validate(match)
    out.job = JobResponse.model_validate(job)
    return out


@router.post("/{job_id}/save", response_model=SavedJobResponse)
async def save_or_shortlist_job(
    job_id: uuid.UUID,
    payload: SaveJobRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SavedJobResponse:
    """Save or shortlist a job for the authenticated user."""
    job_res = await db.execute(select(Job).where(Job.id == job_id))
    if job_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    res = await db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    saved = res.scalar_one_or_none()
    if saved is None:
        saved = SavedJob(
            user_id=current_user.id,
            job_id=job_id,
            status=payload.status,
            notes=payload.notes,
        )
        db.add(saved)
    else:
        saved.status = payload.status
        if payload.notes is not None:
            saved.notes = payload.notes

    await db.commit()
    await db.refresh(saved)
    return SavedJobResponse.model_validate(saved)


@router.delete("/{job_id}/save", status_code=status.HTTP_204_NO_CONTENT)
async def unsave_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Remove a saved/shortlisted job."""
    res = await db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    saved = res.scalar_one_or_none()
    if saved is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found.")
    await db.delete(saved)
    await db.commit()
