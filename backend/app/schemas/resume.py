"""Resume and ResumeVersion API schemas."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ResumeUpdateParsed(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    is_primary: Optional[bool] = None
    parsed_data: Optional[Dict[str, Any]] = None


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    raw_text: str
    parsed_data: Dict[str, Any]
    is_primary: bool
    parse_status: str
    parse_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ResumeCustomizeRequest(BaseModel):
    job_id: uuid.UUID
    title: Optional[str] = Field(default=None, max_length=200)


class ResumeVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    resume_id: uuid.UUID
    job_id: Optional[uuid.UUID] = None
    version_number: int
    title: str
    content_json: Dict[str, Any]
    rendered_markdown: str
    ats_keywords_matched: List[str]
    customization_notes: Optional[str] = None
    pdf_export_path: Optional[str] = None
    docx_export_path: Optional[str] = None
    is_customized: bool
    created_at: datetime
    updated_at: datetime


class ResumeVersionCompareResponse(BaseModel):
    original_resume_id: uuid.UUID
    original_parsed_data: Dict[str, Any]
    version: ResumeVersionResponse
    added_keywords: List[str]
