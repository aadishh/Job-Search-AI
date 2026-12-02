"""Career profile, skills, experience, education, certifications, and preferences routes."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import (
    Certification,
    Education,
    User,
    UserPreference,
    UserProfile,
    UserSkill,
    WorkExperience,
)
from app.schemas.profile import (
    CertificationCreate,
    CertificationResponse,
    EducationCreate,
    EducationResponse,
    FullCareerProfileResponse,
    UserPreferenceResponse,
    UserPreferenceUpdate,
    UserProfileResponse,
    UserProfileUpdate,
    UserSkillCreate,
    UserSkillResponse,
    WorkExperienceCreate,
    WorkExperienceResponse,
    WorkExperienceUpdate,
)

router = APIRouter(prefix="/profile", tags=["Career Profile"])


async def _get_or_create_profile(db: AsyncSession, user: User) -> UserProfile:
    result = await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user.id, full_name=user.full_name, email=user.email)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


async def _get_or_create_preferences(db: AsyncSession, user: User) -> UserPreference:
    result = await db.execute(select(UserPreference).where(UserPreference.user_id == user.id))
    prefs = result.scalar_one_or_none()
    if prefs is None:
        prefs = UserPreference(user_id=user.id)
        db.add(prefs)
        await db.commit()
        await db.refresh(prefs)
    return prefs


@router.get("", response_model=FullCareerProfileResponse)
async def get_full_career_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FullCareerProfileResponse:
    """Return the authenticated user's complete career profile and structured records."""
    profile = await _get_or_create_profile(db, current_user)
    skills_res = await db.execute(
        select(UserSkill).where(UserSkill.user_id == current_user.id).order_by(UserSkill.name)
    )
    exp_res = await db.execute(
        select(WorkExperience)
        .where(WorkExperience.user_id == current_user.id)
        .order_by(WorkExperience.is_current.desc(), WorkExperience.created_at.desc())
    )
    edu_res = await db.execute(
        select(Education).where(Education.user_id == current_user.id).order_by(Education.created_at.desc())
    )
    cert_res = await db.execute(
        select(Certification)
        .where(Certification.user_id == current_user.id)
        .order_by(Certification.created_at.desc())
    )

    return FullCareerProfileResponse(
        profile=UserProfileResponse.model_validate(profile),
        skills=[UserSkillResponse.model_validate(s) for s in skills_res.scalars().all()],
        work_experiences=[WorkExperienceResponse.model_validate(e) for e in exp_res.scalars().all()],
        education=[EducationResponse.model_validate(ed) for ed in edu_res.scalars().all()],
        certifications=[CertificationResponse.model_validate(c) for c in cert_res.scalars().all()],
    )


@router.put("", response_model=UserProfileResponse)
async def update_career_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserProfileResponse:
    """Update core career profile fields and preferences."""
    profile = await _get_or_create_profile(db, current_user)
    data = payload.model_dump(exclude_unset=True)
    if "projects" in data and data["projects"] is not None:
        data["projects"] = [
            p.model_dump() if hasattr(p, "model_dump") else p for p in data["projects"]
        ]
    for key, value in data.items():
        setattr(profile, key, value)
    await db.commit()
    await db.refresh(profile)
    return UserProfileResponse.model_validate(profile)


@router.post("/skills", response_model=UserSkillResponse, status_code=status.HTTP_201_CREATED)
async def add_skill(
    payload: UserSkillCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserSkillResponse:
    """Add or update a skill on the authenticated user's profile."""
    normalized_name = payload.name.strip()
    existing = await db.execute(
        select(UserSkill).where(
            UserSkill.user_id == current_user.id,
            UserSkill.name == normalized_name,
            UserSkill.category == payload.category,
        )
    )
    skill = existing.scalar_one_or_none()
    if skill is not None:
        skill.proficiency = payload.proficiency
        skill.years_experience = payload.years_experience
    else:
        skill = UserSkill(
            user_id=current_user.id,
            name=normalized_name,
            category=payload.category,
            proficiency=payload.proficiency,
            years_experience=payload.years_experience,
        )
        db.add(skill)
    await db.commit()
    await db.refresh(skill)
    return UserSkillResponse.model_validate(skill)


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    skill_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Remove a skill owned by the authenticated user."""
    res = await db.execute(
        select(UserSkill).where(UserSkill.id == skill_id, UserSkill.user_id == current_user.id)
    )
    skill = res.scalar_one_or_none()
    if skill is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")
    await db.delete(skill)
    await db.commit()


@router.post(
    "/experiences", response_model=WorkExperienceResponse, status_code=status.HTTP_201_CREATED
)
async def add_work_experience(
    payload: WorkExperienceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkExperienceResponse:
    """Add a work experience record."""
    exp = WorkExperience(user_id=current_user.id, **payload.model_dump())
    db.add(exp)
    await db.commit()
    await db.refresh(exp)
    return WorkExperienceResponse.model_validate(exp)


@router.patch("/experiences/{exp_id}", response_model=WorkExperienceResponse)
async def update_work_experience(
    exp_id: uuid.UUID,
    payload: WorkExperienceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkExperienceResponse:
    """Update a work experience record owned by the authenticated user."""
    res = await db.execute(
        select(WorkExperience).where(
            WorkExperience.id == exp_id, WorkExperience.user_id == current_user.id
        )
    )
    exp = res.scalar_one_or_none()
    if exp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(exp, key, value)
    await db.commit()
    await db.refresh(exp)
    return WorkExperienceResponse.model_validate(exp)


@router.delete("/experiences/{exp_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_work_experience(
    exp_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a work experience record owned by the authenticated user."""
    res = await db.execute(
        select(WorkExperience).where(
            WorkExperience.id == exp_id, WorkExperience.user_id == current_user.id
        )
    )
    exp = res.scalar_one_or_none()
    if exp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found.")
    await db.delete(exp)
    await db.commit()


@router.post("/education", response_model=EducationResponse, status_code=status.HTTP_201_CREATED)
async def add_education(
    payload: EducationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EducationResponse:
    """Add an education entry."""
    edu = Education(user_id=current_user.id, **payload.model_dump())
    db.add(edu)
    await db.commit()
    await db.refresh(edu)
    return EducationResponse.model_validate(edu)


@router.delete("/education/{edu_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_education(
    edu_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an education entry owned by the authenticated user."""
    res = await db.execute(
        select(Education).where(Education.id == edu_id, Education.user_id == current_user.id)
    )
    edu = res.scalar_one_or_none()
    if edu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Education not found.")
    await db.delete(edu)
    await db.commit()


@router.post(
    "/certifications", response_model=CertificationResponse, status_code=status.HTTP_201_CREATED
)
async def add_certification(
    payload: CertificationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CertificationResponse:
    """Add a certification entry."""
    cert = Certification(user_id=current_user.id, **payload.model_dump())
    db.add(cert)
    await db.commit()
    await db.refresh(cert)
    return CertificationResponse.model_validate(cert)


@router.delete("/certifications/{cert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_certification(
    cert_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a certification owned by the authenticated user."""
    res = await db.execute(
        select(Certification).where(
            Certification.id == cert_id, Certification.user_id == current_user.id
        )
    )
    cert = res.scalar_one_or_none()
    if cert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certification not found.")
    await db.delete(cert)
    await db.commit()


@router.get("/preferences", response_model=UserPreferenceResponse)
async def get_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserPreferenceResponse:
    """Get user matching and job discovery preferences."""
    prefs = await _get_or_create_preferences(db, current_user)
    return UserPreferenceResponse.model_validate(prefs)


@router.put("/preferences", response_model=UserPreferenceResponse)
async def update_preferences(
    payload: UserPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserPreferenceResponse:
    """Update user matching thresholds, preferred sources, and notification settings."""
    prefs = await _get_or_create_preferences(db, current_user)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(prefs, key, value)
    await db.commit()
    await db.refresh(prefs)
    return UserPreferenceResponse.model_validate(prefs)
