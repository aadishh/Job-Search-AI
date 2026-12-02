"""Career profile, skills, experience, education, certifications, and preferences schemas."""

import uuid
from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProjectItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    url: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    highlights: List[str] = Field(default_factory=list)


class UserSkillCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: Literal["technical", "soft", "tool", "language"] = "technical"
    proficiency: Optional[str] = Field(default=None, max_length=40)
    years_experience: Optional[float] = Field(default=None, ge=0, le=60)


class UserSkillResponse(UserSkillCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime


class WorkExperienceCreate(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=200)
    job_title: str = Field(..., min_length=1, max_length=200)
    location: Optional[str] = Field(default=None, max_length=200)
    employment_type: Optional[str] = Field(default=None, max_length=50)
    start_date: Optional[str] = Field(default=None, max_length=30)
    end_date: Optional[str] = Field(default=None, max_length=30)
    is_current: bool = False
    description: Optional[str] = None
    achievements: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)


class WorkExperienceUpdate(BaseModel):
    company_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    job_title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    location: Optional[str] = None
    employment_type: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: Optional[bool] = None
    description: Optional[str] = None
    achievements: Optional[List[str]] = None
    technologies: Optional[List[str]] = None


class WorkExperienceResponse(WorkExperienceCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime


class EducationCreate(BaseModel):
    institution: str = Field(..., min_length=1, max_length=250)
    degree: str = Field(..., min_length=1, max_length=200)
    field_of_study: Optional[str] = Field(default=None, max_length=200)
    start_date: Optional[str] = Field(default=None, max_length=30)
    end_date: Optional[str] = Field(default=None, max_length=30)
    grade: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = None


class EducationResponse(EducationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime


class CertificationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=250)
    issuing_organization: Optional[str] = Field(default=None, max_length=250)
    issue_date: Optional[str] = Field(default=None, max_length=30)
    expiry_date: Optional[str] = Field(default=None, max_length=30)
    credential_id: Optional[str] = Field(default=None, max_length=120)
    credential_url: Optional[str] = Field(default=None, max_length=500)


class CertificationResponse(CertificationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=200)
    email: Optional[str] = Field(default=None, max_length=320)
    phone: Optional[str] = Field(default=None, max_length=50)
    location: Optional[str] = Field(default=None, max_length=200)
    linkedin_url: Optional[str] = Field(default=None, max_length=500)
    github_url: Optional[str] = Field(default=None, max_length=500)
    portfolio_url: Optional[str] = Field(default=None, max_length=500)
    headline: Optional[str] = Field(default=None, max_length=300)
    summary: Optional[str] = None
    current_job_title: Optional[str] = Field(default=None, max_length=200)
    years_of_experience: Optional[float] = Field(default=None, ge=0, le=60)
    preferred_countries: Optional[List[str]] = None
    preferred_locations: Optional[List[str]] = None
    work_mode_preference: Optional[Literal["remote", "hybrid", "onsite", "flexible"]] = None
    expected_salary_min: Optional[int] = Field(default=None, ge=0)
    expected_salary_max: Optional[int] = Field(default=None, ge=0)
    salary_currency: Optional[str] = Field(default=None, max_length=10)
    preferred_job_roles: Optional[List[str]] = None
    notice_period_days: Optional[int] = Field(default=None, ge=0, le=365)
    availability_date: Optional[date] = None
    work_authorization: Optional[str] = Field(default=None, max_length=200)
    requires_visa_sponsorship: Optional[bool] = None
    projects: Optional[List[ProjectItem]] = None


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: str
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    headline: Optional[str] = None
    summary: Optional[str] = None
    current_job_title: Optional[str] = None
    years_of_experience: float
    preferred_countries: List[str] = Field(default_factory=list)
    preferred_locations: List[str] = Field(default_factory=list)
    work_mode_preference: str
    expected_salary_min: Optional[int] = None
    expected_salary_max: Optional[int] = None
    salary_currency: str
    preferred_job_roles: List[str] = Field(default_factory=list)
    notice_period_days: Optional[int] = None
    availability_date: Optional[date] = None
    work_authorization: Optional[str] = None
    requires_visa_sponsorship: bool
    projects: List[ProjectItem] = Field(default_factory=list)
    updated_at: datetime


class FullCareerProfileResponse(BaseModel):
    profile: UserProfileResponse
    skills: List[UserSkillResponse] = Field(default_factory=list)
    work_experiences: List[WorkExperienceResponse] = Field(default_factory=list)
    education: List[EducationResponse] = Field(default_factory=list)
    certifications: List[CertificationResponse] = Field(default_factory=list)


class UserPreferenceUpdate(BaseModel):
    min_match_threshold: Optional[float] = Field(default=None, ge=0, le=100)
    auto_analyze_jobs: Optional[bool] = None
    auto_match_jobs: Optional[bool] = None
    email_notifications: Optional[bool] = None
    reminder_days_before_followup: Optional[int] = Field(default=None, ge=1, le=90)
    preferred_sources: Optional[List[str]] = None
    target_keywords: Optional[List[str]] = None
    greenhouse_boards: Optional[List[str]] = None
    lever_sites: Optional[List[str]] = None
    rss_feeds: Optional[List[str]] = None


class UserPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    min_match_threshold: float
    auto_analyze_jobs: bool
    auto_match_jobs: bool
    email_notifications: bool
    reminder_days_before_followup: int
    preferred_sources: List[str]
    target_keywords: List[str]
    greenhouse_boards: List[str]
    lever_sites: List[str]
    rss_feeds: List[str]
    updated_at: datetime
