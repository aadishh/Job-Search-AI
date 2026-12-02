"""Cover letter, application tracking, Playwright approval, and assistant schemas."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class CoverLetterGenerateRequest(BaseModel):
    job_id: uuid.UUID
    resume_id: Optional[uuid.UUID] = None
    tone: Literal["professional", "enthusiastic", "concise", "executive"] = "professional"


class CoverLetterUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=250)
    content: Optional[str] = None
    tone: Optional[str] = None


class CoverLetterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    job_id: Optional[uuid.UUID] = None
    resume_id: Optional[uuid.UUID] = None
    title: str
    company_name: str
    job_title: str
    content: str
    tone: str
    created_at: datetime
    updated_at: datetime


ApplicationStatusType = Literal[
    "saved",
    "shortlisted",
    "prepared",
    "awaiting_approval",
    "approved",
    "submitted",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
    "manual_required",
]


class ApplicationCreateRequest(BaseModel):
    job_id: uuid.UUID
    resume_version_id: Optional[uuid.UUID] = None
    cover_letter_id: Optional[uuid.UUID] = None
    status: ApplicationStatusType = "saved"
    notes: Optional[str] = None


class ApplicationUpdateRequest(BaseModel):
    status: Optional[ApplicationStatusType] = None
    resume_version_id: Optional[uuid.UUID] = None
    cover_letter_id: Optional[uuid.UUID] = None
    follow_up_date: Optional[datetime] = None
    notes: Optional[str] = None


class ApplicationPrepareRequest(BaseModel):
    resume_version_id: Optional[uuid.UUID] = None
    cover_letter_id: Optional[uuid.UUID] = None
    custom_answers: Dict[str, str] = Field(default_factory=dict)


class ApplicationApproveRequest(BaseModel):
    approved: bool
    confirm_submission: bool = False
    edited_answers: Optional[Dict[str, str]] = None


class ApplicationEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    details: Dict[str, Any]
    created_at: datetime


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    job_id: uuid.UUID
    resume_version_id: Optional[uuid.UUID] = None
    cover_letter_id: Optional[uuid.UUID] = None
    status: str
    application_url: str
    automation_permitted: bool
    form_fields_snapshot: Dict[str, Any]
    prepared_answers: Dict[str, Any]
    user_approved: bool
    approved_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    confirmation_reference: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    events: List[ApplicationEventResponse] = Field(default_factory=list)


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    job_id: Optional[uuid.UUID] = None


class AssistantChatResponse(BaseModel):
    answer: str
    suggested_actions: List[str] = Field(default_factory=list)
    referenced_job_ids: List[str] = Field(default_factory=list)


class DashboardSummaryResponse(BaseModel):
    total_jobs_discovered: int
    high_match_jobs: int
    saved_jobs: int
    applications_submitted: int
    interviews: int
    offers: int
    rejections: int
    response_rate_percent: float
    recent_matches: List[Dict[str, Any]]
    recommended_actions: List[str]
