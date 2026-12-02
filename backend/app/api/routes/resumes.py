"""Resume upload, parsing, editing, versioning, customization, and export routes."""

import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.resume_agent import ResumeAgent
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.session import get_db
from app.models.job import Job
from app.models.resume import Resume, ResumeVersion
from app.models.user import (
    Certification,
    Education,
    User,
    UserProfile,
    UserSkill,
    WorkExperience,
)
from app.schemas.resume import (
    ResumeCustomizeRequest,
    ResumeResponse,
    ResumeUpdateParsed,
    ResumeVersionCompareResponse,
    ResumeVersionResponse,
)
from app.services.export_service import export_resume_to_docx, export_resume_to_pdf
from app.services.gemini_service import GeminiServiceError, get_gemini_service
from app.services.resume_service import ResumeService, render_resume_markdown

router = APIRouter(prefix="/resumes", tags=["Resumes"])


async def _get_owned_resume(db: AsyncSession, user_id: uuid.UUID, resume_id: uuid.UUID) -> Resume:
    res = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = res.scalar_one_or_none()
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    return resume


@router.post("/upload", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    is_primary: bool = Form(default=False),
    auto_parse: bool = Form(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Upload a PDF or DOCX resume, extract text, and parse with Gemini."""
    settings = get_settings()
    file_bytes = await file.read()
    service = ResumeService(get_gemini_service(), settings)
    try:
        resume, _ = await service.upload_and_create_resume(
            user_id=current_user.id,
            filename=file.filename or "resume.pdf",
            content_type=file.content_type,
            file_bytes=file_bytes,
            title=title,
            is_primary=is_primary,
            auto_parse=auto_parse,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return ResumeResponse.model_validate(resume)


@router.get("", response_model=List[ResumeResponse])
async def list_resumes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ResumeResponse]:
    """List all resumes uploaded by the authenticated user."""
    res = await db.execute(
        select(Resume)
        .where(Resume.user_id == current_user.id)
        .order_by(Resume.is_primary.desc(), Resume.created_at.desc())
    )
    return [ResumeResponse.model_validate(r) for r in res.scalars().all()]


@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Fetch a specific resume owned by the authenticated user."""
    resume = await _get_owned_resume(db, current_user.id, resume_id)
    return ResumeResponse.model_validate(resume)


@router.patch("/{resume_id}", response_model=ResumeResponse)
async def update_resume(
    resume_id: uuid.UUID,
    payload: ResumeUpdateParsed,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Edit parsed resume JSON, title, or primary status."""
    resume = await _get_owned_resume(db, current_user.id, resume_id)
    if payload.title is not None:
        resume.title = payload.title
    if payload.is_primary is True:
        await db.execute(
            update(Resume).where(Resume.user_id == current_user.id).values(is_primary=False)
        )
        resume.is_primary = True
    elif payload.is_primary is False:
        resume.is_primary = False
    if payload.parsed_data is not None:
        resume.parsed_data = payload.parsed_data
        resume.parse_status = "completed"
        resume.parse_error = None
    await db.commit()
    await db.refresh(resume)
    return ResumeResponse.model_validate(resume)


@router.post("/{resume_id}/parse", response_model=ResumeResponse)
async def reparse_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Re-run Gemini structured parsing on an uploaded resume."""
    resume = await _get_owned_resume(db, current_user.id, resume_id)
    service = ResumeService(get_gemini_service(), get_settings())
    try:
        parsed = await service.parse_resume_text(resume.raw_text, current_user.id, db)
        resume.parsed_data = parsed.model_dump()
        resume.parse_status = "completed"
        resume.parse_error = None
        await db.commit()
        await db.refresh(resume)
    except GeminiServiceError as exc:
        resume.parse_status = "failed"
        resume.parse_error = str(exc)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Gemini parsing failed: {exc}"
        ) from exc
    return ResumeResponse.model_validate(resume)


@router.post("/{resume_id}/sync-profile", status_code=status.HTTP_200_OK)
async def sync_resume_to_profile(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Populate career profile, skills, experience, education, and certs from parsed resume JSON."""
    resume = await _get_owned_resume(db, current_user.id, resume_id)
    parsed = resume.parsed_data or {}
    if not parsed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resume has no parsed data yet.",
        )

    prof_res = await db.execute(select(UserProfile).where(UserProfile.user_id == current_user.id))
    profile = prof_res.scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=current_user.id, full_name=current_user.full_name, email=current_user.email)
        db.add(profile)

    for field in ["full_name", "email", "phone", "location", "linkedin_url", "github_url", "headline", "summary"]:
        if parsed.get(field) and not getattr(profile, field):
            setattr(profile, field, parsed[field])
    if parsed.get("years_of_experience") is not None and profile.years_of_experience == 0.0:
        profile.years_of_experience = float(parsed["years_of_experience"])
    if parsed.get("projects") and not profile.projects:
        profile.projects = parsed["projects"]

    existing_skills_res = await db.execute(
        select(UserSkill.name, UserSkill.category).where(UserSkill.user_id == current_user.id)
    )
    existing_skill_keys = {(row[0].lower(), row[1]) for row in existing_skills_res.all()}

    added_skills = 0
    for cat, key in [("technical", "technical_skills"), ("soft", "soft_skills")]:
        for skill_name in parsed.get(key) or []:
            s = str(skill_name).strip()
            if s and (s.lower(), cat) not in existing_skill_keys:
                db.add(UserSkill(user_id=current_user.id, name=s[:120], category=cat))
                existing_skill_keys.add((s.lower(), cat))
                added_skills += 1

    existing_exp_res = await db.execute(
        select(WorkExperience.company_name, WorkExperience.job_title).where(
            WorkExperience.user_id == current_user.id
        )
    )
    existing_exp = {(r[0].lower(), r[1].lower()) for r in existing_exp_res.all()}
    for exp in parsed.get("experiences") or []:
        comp = str(exp.get("company_name") or "").strip()
        title = str(exp.get("job_title") or "").strip()
        if comp and title and (comp.lower(), title.lower()) not in existing_exp:
            db.add(
                WorkExperience(
                    user_id=current_user.id,
                    company_name=comp[:200],
                    job_title=title[:200],
                    location=exp.get("location"),
                    start_date=exp.get("start_date"),
                    end_date=exp.get("end_date"),
                    is_current=bool(exp.get("is_current", False)),
                    description=exp.get("description"),
                    achievements=exp.get("achievements") or [],
                    technologies=exp.get("technologies") or [],
                )
            )

    existing_edu_res = await db.execute(
        select(Education.institution, Education.degree).where(Education.user_id == current_user.id)
    )
    existing_edu = {(r[0].lower(), r[1].lower()) for r in existing_edu_res.all()}
    for edu in parsed.get("education") or []:
        inst = str(edu.get("institution") or "").strip()
        deg = str(edu.get("degree") or "").strip()
        if inst and deg and (inst.lower(), deg.lower()) not in existing_edu:
            db.add(
                Education(
                    user_id=current_user.id,
                    institution=inst[:250],
                    degree=deg[:200],
                    field_of_study=edu.get("field_of_study"),
                    start_date=edu.get("start_date"),
                    end_date=edu.get("end_date"),
                    grade=edu.get("grade"),
                )
            )

    existing_cert_res = await db.execute(
        select(Certification.name).where(Certification.user_id == current_user.id)
    )
    existing_certs = {r[0].lower() for r in existing_cert_res.all()}
    for cert in parsed.get("certifications") or []:
        cname = str(cert.get("name") or "").strip()
        if cname and cname.lower() not in existing_certs:
            db.add(
                Certification(
                    user_id=current_user.id,
                    name=cname[:250],
                    issuing_organization=cert.get("issuing_organization"),
                    issue_date=cert.get("issue_date"),
                    credential_id=cert.get("credential_id"),
                )
            )

    await db.commit()
    return {"status": "synced", "added_skills": added_skills}


@router.post("/{resume_id}/customize", response_model=ResumeVersionResponse, status_code=status.HTTP_201_CREATED)
async def customize_resume_for_job(
    resume_id: uuid.UUID,
    payload: ResumeCustomizeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeVersionResponse:
    """Generate a fact-preserving, ATS-optimized resume version for a target job."""
    resume = await _get_owned_resume(db, current_user.id, resume_id)
    job_res = await db.execute(select(Job).where(Job.id == payload.job_id))
    job = job_res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    agent = ResumeAgent(get_gemini_service())
    try:
        version = await agent.customize(
            user=current_user,
            resume=resume,
            job=job,
            db=db,
            custom_title=payload.title,
        )
    except GeminiServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Resume customization failed: {exc}"
        ) from exc
    return ResumeVersionResponse.model_validate(version)


@router.get("/{resume_id}/versions", response_model=List[ResumeVersionResponse])
async def list_resume_versions(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ResumeVersionResponse]:
    """List all versions (original and customized) of a resume."""
    await _get_owned_resume(db, current_user.id, resume_id)
    res = await db.execute(
        select(ResumeVersion)
        .where(
            ResumeVersion.resume_id == resume_id,
            ResumeVersion.user_id == current_user.id,
        )
        .order_by(ResumeVersion.version_number.desc())
    )
    return [ResumeVersionResponse.model_validate(v) for v in res.scalars().all()]


@router.get("/versions/{version_id}/compare", response_model=ResumeVersionCompareResponse)
async def compare_resume_version(
    version_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeVersionCompareResponse:
    """Compare a customized resume version against the original parsed resume."""
    res = await db.execute(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == current_user.id,
        )
    )
    version = res.scalar_one_or_none()
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume version not found.")

    resume = await _get_owned_resume(db, current_user.id, version.resume_id)
    orig_skills = {
        s.lower()
        for s in (resume.parsed_data.get("technical_skills") or [])
    }
    added_kw = [kw for kw in version.ats_keywords_matched if kw.lower() not in orig_skills]
    return ResumeVersionCompareResponse(
        original_resume_id=resume.id,
        original_parsed_data=resume.parsed_data,
        version=ResumeVersionResponse.model_validate(version),
        added_keywords=added_kw,
    )


@router.get("/versions/{version_id}/export/{fmt}")
async def export_resume_version(
    version_id: uuid.UUID,
    fmt: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Export a resume version as PDF or DOCX."""
    fmt_lower = fmt.lower()
    if fmt_lower not in {"pdf", "docx"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Format must be pdf or docx.")

    res = await db.execute(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == current_user.id,
        )
    )
    version = res.scalar_one_or_none()
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume version not found.")

    prof_res = await db.execute(select(UserProfile).where(UserProfile.user_id == current_user.id))
    profile = prof_res.scalar_one_or_none()
    header_info = {
        "full_name": profile.full_name if profile else current_user.full_name,
        "email": profile.email if profile else current_user.email,
        "phone": profile.phone if profile else None,
        "location": profile.location if profile else None,
        "linkedin_url": profile.linkedin_url if profile else None,
    }
    settings = get_settings()
    if fmt_lower == "pdf":
        path = export_resume_to_pdf(
            current_user.id, version.id, version.content_json, header_info, settings
        )
        version.pdf_export_path = str(path)
        media_type = "application/pdf"
    else:
        path = export_resume_to_docx(
            current_user.id, version.id, version.content_json, header_info, settings
        )
        version.docx_export_path = str(path)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    await db.commit()
    return FileResponse(path=str(path), media_type=media_type, filename=path.name)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a resume owned by the authenticated user."""
    resume = await _get_owned_resume(db, current_user.id, resume_id)
    file_path = Path(resume.file_path)
    await db.delete(resume)
    await db.commit()
    if file_path.exists():
        file_path.unlink(missing_ok=True)
