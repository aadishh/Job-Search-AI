"""Cover letter generation, editing, regeneration, and export routes."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.session import get_db
from app.models.application import CoverLetter
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.application import (
    CoverLetterGenerateRequest,
    CoverLetterResponse,
    CoverLetterUpdateRequest,
)
from app.services.cover_letter_service import CoverLetterService
from app.services.export_service import export_text_to_docx, export_text_to_pdf
from app.services.gemini_service import GeminiServiceError, get_gemini_service

router = APIRouter(prefix="/cover-letters", tags=["Cover Letters"])


async def _get_owned_letter(
    db: AsyncSession, user_id: uuid.UUID, letter_id: uuid.UUID
) -> CoverLetter:
    res = await db.execute(
        select(CoverLetter).where(
            CoverLetter.id == letter_id, CoverLetter.user_id == user_id
        )
    )
    letter = res.scalar_one_or_none()
    if letter is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cover letter not found.")
    return letter


@router.post("/generate", response_model=CoverLetterResponse, status_code=status.HTTP_201_CREATED)
async def generate_cover_letter(
    payload: CoverLetterGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CoverLetterResponse:
    """Generate a tailored cover letter for a job."""
    job_res = await db.execute(select(Job).where(Job.id == payload.job_id))
    job = job_res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    resume = None
    if payload.resume_id is not None:
        res_q = await db.execute(
            select(Resume).where(
                Resume.id == payload.resume_id, Resume.user_id == current_user.id
            )
        )
        resume = res_q.scalar_one_or_none()
        if resume is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")

    service = CoverLetterService(get_gemini_service())
    try:
        letter = await service.generate_for_job(
            user=current_user, job=job, db=db, resume=resume, tone=payload.tone
        )
    except GeminiServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Cover letter generation failed: {exc}"
        ) from exc
    return CoverLetterResponse.model_validate(letter)


@router.get("", response_model=List[CoverLetterResponse])
async def list_cover_letters(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[CoverLetterResponse]:
    """List cover letters belonging to the authenticated user."""
    res = await db.execute(
        select(CoverLetter)
        .where(CoverLetter.user_id == current_user.id)
        .order_by(CoverLetter.created_at.desc())
    )
    return [CoverLetterResponse.model_validate(c) for c in res.scalars().all()]


@router.get("/{letter_id}", response_model=CoverLetterResponse)
async def get_cover_letter(
    letter_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CoverLetterResponse:
    letter = await _get_owned_letter(db, current_user.id, letter_id)
    return CoverLetterResponse.model_validate(letter)


@router.patch("/{letter_id}", response_model=CoverLetterResponse)
async def update_cover_letter(
    letter_id: uuid.UUID,
    payload: CoverLetterUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CoverLetterResponse:
    """Edit an existing cover letter."""
    letter = await _get_owned_letter(db, current_user.id, letter_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(letter, k, v)
    await db.commit()
    await db.refresh(letter)
    return CoverLetterResponse.model_validate(letter)


@router.post("/{letter_id}/regenerate", response_model=CoverLetterResponse)
async def regenerate_cover_letter(
    letter_id: uuid.UUID,
    tone: str = "professional",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CoverLetterResponse:
    """Regenerate cover letter content for its linked job."""
    letter = await _get_owned_letter(db, current_user.id, letter_id)
    if letter.job_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cover letter is not linked to a job.",
        )
    job_res = await db.execute(select(Job).where(Job.id == letter.job_id))
    job = job_res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked job not found.")

    resume = None
    if letter.resume_id:
        r_res = await db.execute(
            select(Resume).where(Resume.id == letter.resume_id, Resume.user_id == current_user.id)
        )
        resume = r_res.scalar_one_or_none()

    service = CoverLetterService(get_gemini_service())
    try:
        new_letter = await service.generate_for_job(
            user=current_user, job=job, db=db, resume=resume, tone=tone
        )
    except GeminiServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Regeneration failed: {exc}"
        ) from exc

    letter.content = new_letter.content
    letter.tone = tone
    await db.delete(new_letter)
    await db.commit()
    await db.refresh(letter)
    return CoverLetterResponse.model_validate(letter)


@router.get("/{letter_id}/export/{fmt}")
async def export_cover_letter(
    letter_id: uuid.UUID,
    fmt: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Export cover letter as PDF or DOCX."""
    fmt_lower = fmt.lower()
    if fmt_lower not in {"pdf", "docx"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Format must be pdf or docx.")
    letter = await _get_owned_letter(db, current_user.id, letter_id)
    settings = get_settings()
    if fmt_lower == "pdf":
        path = export_text_to_pdf(
            current_user.id, "cover_letter", letter.id, letter.title, letter.content, settings
        )
        media_type = "application/pdf"
    else:
        path = export_text_to_docx(
            current_user.id, "cover_letter", letter.id, letter.title, letter.content, settings
        )
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return FileResponse(path=str(path), media_type=media_type, filename=path.name)


@router.delete("/{letter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cover_letter(
    letter_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    letter = await _get_owned_letter(db, current_user.id, letter_id)
    await db.delete(letter)
    await db.commit()
