"""Job discovery, search, analysis, and matching schemas."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class JobSkillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    requirement_type: str


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str
    source: str
    title: str
    company_name: str
    description: str
    requirements_summary: Optional[str] = None
    experience_level: Optional[str] = None
    min_years_experience: Optional[float] = None
    location: Optional[str] = None
    country: Optional[str] = None
    remote_eligible: bool
    remote_type: str
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    salary_text: Optional[str] = None
    employment_type: Optional[str] = None
    application_url: str
    international_applicants_explicit: bool
    visa_sponsorship_stated: Optional[bool] = None
    posted_at: Optional[datetime] = None
    discovered_at: datetime
    analysis_status: str
    analyzed_data: Dict[str, Any] = Field(default_factory=dict)
    skills: List[JobSkillResponse] = Field(default_factory=list)


class JobListResponse(BaseModel):
    items: List[JobResponse]
    total: int
    page: int
    page_size: int
    pages: int


class JobDiscoverRequest(BaseModel):
    query: str = Field(default="", max_length=200)
    location: Optional[str] = Field(default=None, max_length=120)
    country: Optional[str] = Field(default=None, max_length=120)
    remote_only: bool = False
    sources: List[Literal["greenhouse", "lever", "remotive", "arbeitnow", "rss"]] = Field(
        default_factory=lambda: ["remotive", "arbeitnow"]
    )
    greenhouse_boards: List[str] = Field(default_factory=list)
    lever_sites: List[str] = Field(default_factory=list)
    rss_feeds: List[str] = Field(default_factory=list)
    limit_per_source: int = Field(default=25, ge=1, le=100)


class JobDiscoverResponse(BaseModel):
    fetched_count: int
    created_count: int
    duplicate_count: int
    sources_queried: List[str]
    errors: Dict[str, str] = Field(default_factory=dict)


class JobMatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    job_id: uuid.UUID
    resume_id: Optional[uuid.UUID] = None
    overall_score: float
    technical_skill_score: float
    experience_score: float
    education_score: float
    location_score: float
    remote_score: float
    semantic_score: float
    matching_skills: List[str]
    missing_skills: List[str]
    reasons: List[str]
    improvement_suggestions: List[str]
    analysis_notes: Optional[str] = None
    computed_at: datetime
    job: Optional[JobResponse] = None


class SaveJobRequest(BaseModel):
    status: Literal["saved", "shortlisted", "archived"] = "saved"
    notes: Optional[str] = None


class SavedJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    job_id: uuid.UUID
    status: str
    notes: Optional[str] = None
    created_at: datetime
    job: Optional[JobResponse] = None
