"""Job, JobSkill, JobMatch, and SavedJob ORM models."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.database.types import EmbeddingVector, JSONBType


class Job(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Normalized job listing discovered from permitted external sources."""

    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_source_external", "source", "external_id"),
        Index("ix_jobs_posted_at", "posted_at"),
    )

    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str] = mapped_column(
        String(50), index=True, nullable=False
    )  # greenhouse | lever | remotive | arbeitnow | rss | manual
    dedup_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), index=True, nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requirements_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    experience_level: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    min_years_experience: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(250), index=True, nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(120), index=True, nullable=True)
    remote_eligible: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    remote_type: Mapped[str] = mapped_column(
        String(30), default="unknown", nullable=False
    )  # remote | hybrid | onsite | unknown
    salary_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    salary_text: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    employment_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    application_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    international_applicants_explicit: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    visa_sponsorship_stated: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    analysis_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending | completed | failed
    analyzed_data: Mapped[Dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    embedding: Mapped[Optional[List[float]]] = mapped_column(EmbeddingVector(768), nullable=True)
    raw_payload: Mapped[Dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)

    skills: Mapped[List["JobSkill"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )


class JobSkill(Base, UUIDPrimaryKeyMixin):
    """Skill or keyword extracted from a job listing."""

    __tablename__ = "job_skills"
    __table_args__ = (
        UniqueConstraint("job_id", "name", "requirement_type", name="uq_job_skill_req"),
        Index("ix_job_skills_name", "name"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    requirement_type: Mapped[str] = mapped_column(
        String(30), default="required", nullable=False
    )  # required | preferred | keyword
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    job: Mapped["Job"] = relationship(back_populates="skills")


class JobMatch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-user hybrid match score and breakdown for a job."""

    __tablename__ = "job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_user_job_match"),
        Index("ix_job_matches_user_score", "user_id", "overall_score"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resume_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    technical_skill_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    experience_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    education_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    location_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    remote_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    semantic_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    matching_skills: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    missing_skills: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    reasons: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    improvement_suggestions: Mapped[List[str]] = mapped_column(
        JSONBType, default=list, nullable=False
    )
    analysis_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class SavedJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """User bookmarked or shortlisted job."""

    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_saved_job"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30), default="saved", nullable=False
    )  # saved | shortlisted | archived
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
