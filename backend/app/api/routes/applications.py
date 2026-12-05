"""Job application tracking, preparation, approval gate, and audit event routes."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.application import Application
from app.models.job import Job
from app.models.user import User
from app.schemas.application import (
    ApplicationApproveRequest,
    ApplicationCreateRequest,
    ApplicationPrepareRequest,
    ApplicationResponse,
    ApplicationUpdateRequest,
)
from app.services.application_service import ApplicationService

router = APIRouter(prefix="/applications", tags=["Applications"])


async def _get_owned_application(
    db: AsyncSession, user_id: uuid.UUID, app_id: uuid.UUID
) -> Application:
    res = await db.execute(
        select(Application)
        .options(selectinload(Application.events))
        .where(Application.id == app_id, Application.user_id == user_id)
    )
    app = res.scalar_one_or_none()
    if app is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    return app


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    """Create a tracked job application record."""
    job_res = await db.execute(select(Job).where(Job.id == payload.job_id))
    job = job_res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    app_obj = Application(
        user_id=current_user.id,
        job_id=job.id,
        resume_version_id=payload.resume_version_id,
        cover_letter_id=payload.cover_letter_id,
        status=payload.status,
        application_url=job.application_url,
        notes=payload.notes,
    )
    db.add(app_obj)
    await db.flush()

    svc = ApplicationService()
    await svc.record_event(
        db,
        user_id=current_user.id,
        application_id=app_obj.id,
        event_type="application_created",
        to_status=app_obj.status,
        details={"job_title": job.title, "company_name": job.company_name},
    )
    await db.commit()
    loaded = await _get_owned_application(db, current_user.id, app_obj.id)
    return ApplicationResponse.model_validate(loaded)


@router.get("", response_model=List[ApplicationResponse])
async def list_applications(
    status_filter: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ApplicationResponse]:
    """List tracked applications for the Kanban board and tracker."""
    stmt = (
        select(Application)
        .options(selectinload(Application.events))
        .where(Application.user_id == current_user.id)
    )
    if status_filter:
        stmt = stmt.where(Application.status == status_filter)
    stmt = stmt.order_by(Application.updated_at.desc())
    res = await db.execute(stmt)
    return [ApplicationResponse.model_validate(a) for a in res.scalars().unique().all()]


@router.get("/{app_id}", response_model=ApplicationResponse)
async def get_application(
    app_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    app_obj = await _get_owned_application(db, current_user.id, app_id)
    return ApplicationResponse.model_validate(app_obj)


@router.patch("/{app_id}", response_model=ApplicationResponse)
async def update_application(
    app_id: uuid.UUID,
    payload: ApplicationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    """Update application Kanban status, notes, documents, or follow-up date."""
    app_obj = await _get_owned_application(db, current_user.id, app_id)
    prev_status = app_obj.status
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(app_obj, k, v)

    if payload.status and payload.status != prev_status:
        svc = ApplicationService()
        await svc.record_event(
            db,
            user_id=current_user.id,
            application_id=app_obj.id,
            event_type="status_updated",
            from_status=prev_status,
            to_status=payload.status,
        )
    await db.commit()
    loaded = await _get_owned_application(db, current_user.id, app_obj.id)
    return ApplicationResponse.model_validate(loaded)


@router.post("/{app_id}/prepare", response_model=ApplicationResponse)
async def prepare_application(
    app_id: uuid.UUID,
    payload: ApplicationPrepareRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    """Inspect form permissions, prepare verified field answers, and generate pre-submit preview."""
    app_obj = await _get_owned_application(db, current_user.id, app_id)
    svc = ApplicationService()
    await svc.prepare_application(
        user=current_user,
        application=app_obj,
        db=db,
        resume_version_id=payload.resume_version_id,
        cover_letter_id=payload.cover_letter_id,
        custom_answers=payload.custom_answers,
    )
    loaded = await _get_owned_application(db, current_user.id, app_obj.id)
    return ApplicationResponse.model_validate(loaded)


@router.post("/{app_id}/approve", response_model=ApplicationResponse)
async def approve_application(
    app_id: uuid.UUID,
    payload: ApplicationApproveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    """Explicit human-approval endpoint before submitting or finalizing a job application."""
    app_obj = await _get_owned_application(db, current_user.id, app_id)
    svc = ApplicationService()
    await svc.approve_and_submit(
        user=current_user,
        application=app_obj,
        approved=payload.approved,
        confirm_submission=payload.confirm_submission,
        edited_answers=payload.edited_answers,
        db=db,
    )
    loaded = await _get_owned_application(db, current_user.id, app_obj.id)
    return ApplicationResponse.model_validate(loaded)


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    app_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    app_obj = await _get_owned_application(db, current_user.id, app_id)
    await db.delete(app_obj)
    await db.commit()
