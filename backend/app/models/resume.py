"""Resume and ResumeVersion ORM models."""

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.database.types import EmbeddingVector, JSONBType


class Resume(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Uploaded original resume and structured parsed representation."""

    __tablename__ = "resumes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf | docx
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    parsed_data: Mapped[Dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    parse_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending | completed | failed
    parse_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    embedding: Mapped[Optional[List[float]]] = mapped_column(EmbeddingVector(768), nullable=True)

    versions: Mapped[List["ResumeVersion"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
    )


class ResumeVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable original or job-customized resume version."""

    __tablename__ = "resume_versions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content_json: Mapped[Dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    rendered_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ats_keywords_matched: Mapped[List[str]] = mapped_column(JSONBType, default=list, nullable=False)
    customization_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pdf_export_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    docx_export_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_customized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    resume: Mapped["Resume"] = relationship(back_populates="versions")
