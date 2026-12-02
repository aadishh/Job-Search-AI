"""User, career profile, skills, experience, education, certifications, and preferences ORM models."""

import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    Date,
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

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.database.types import EmbeddingVector, JSONBType


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Registered platform user."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    profile: Mapped[Optional["UserProfile"]] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    preferences: Mapped[Optional["UserPreference"]] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    skills: Mapped[List["UserSkill"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    work_experiences: Mapped[List["WorkExperience"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    education_entries: Mapped[List["Education"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    certifications: Mapped[List["Certification"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Detailed career profile for a user."""

    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    email: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    github_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    portfolio_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    headline: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    current_job_title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    years_of_experience: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    preferred_countries: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    preferred_locations: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    work_mode_preference: Mapped[str] = mapped_column(
        String(30), default="flexible", nullable=False
    )  # remote | hybrid | onsite | flexible
    expected_salary_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    expected_salary_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    preferred_job_roles: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    notice_period_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    availability_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    work_authorization: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    requires_visa_sponsorship: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    projects: Mapped[List[Dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    profile_embedding: Mapped[Optional[List[float]]] = mapped_column(
        EmbeddingVector(768), nullable=True
    )

    user: Mapped["User"] = relationship(back_populates="profile")


class UserSkill(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Technical or soft skill belonging to a user."""

    __tablename__ = "user_skills"
    __table_args__ = (
        UniqueConstraint("user_id", "name", "category", name="uq_user_skill_name_cat"),
        Index("ix_user_skills_user_cat", "user_id", "category"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(
        String(30), default="technical", nullable=False
    )  # technical | soft | tool | language
    proficiency: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    years_experience: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    user: Mapped["User"] = relationship(back_populates="skills")


class WorkExperience(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """User employment history record."""

    __tablename__ = "work_experiences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    job_title: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    employment_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    start_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    end_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    achievements: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    technologies: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)

    user: Mapped["User"] = relationship(back_populates="work_experiences")


class Education(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """User academic degree or coursework record."""

    __tablename__ = "education"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    institution: Mapped[str] = mapped_column(String(250), nullable=False)
    degree: Mapped[str] = mapped_column(String(200), nullable=False)
    field_of_study: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    start_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    end_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    grade: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="education_entries")


class Certification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Professional certifications held by a user."""

    __tablename__ = "certifications"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    issuing_organization: Mapped[Optional[str]] = mapped_column(String(250), nullable=True)
    issue_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    expiry_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    credential_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    credential_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    user: Mapped["User"] = relationship(back_populates="certifications")


class UserPreference(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """User matching thresholds, source feeds, and notification preferences."""

    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    min_match_threshold: Mapped[float] = mapped_column(Float, default=60.0, nullable=False)
    auto_analyze_jobs: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_match_jobs: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reminder_days_before_followup: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    preferred_sources: Mapped[List[str]] = mapped_column(
        JSONBType,
        default=lambda: ["remotive", "arbeitnow", "greenhouse", "lever"],
        nullable=False,
    )
    target_keywords: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    greenhouse_boards: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    lever_sites: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    rss_feeds: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)

    user: Mapped["User"] = relationship(back_populates="preferences")
