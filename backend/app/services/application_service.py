"""Application lifecycle, preparation preview, explicit human approval, and audit events."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.application_agent import ApplicationAgent
from app.models.application import Application, ApplicationEvent, CoverLetter
from app.models.job import Job
from app.models.resume import Resume, ResumeVersion
from app.models.user import User, UserProfile


class ApplicationService:
    """Manages job application tracking, preparation, human-approval gating, and audit logs."""

    def __init__(self, agent: Optional[ApplicationAgent] = None) -> None:
        self.agent = agent or ApplicationAgent()

    async def record_event(
        self,
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        application_id: uuid.UUID,
        event_type: str,
        from_status: Optional[str] = None,
        to_status: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> ApplicationEvent:
        ev = ApplicationEvent(
            user_id=user_id,
            application_id=application_id,
            event_type=event_type,
            from_status=from_status,
            to_status=to_status,
            details=details or {},
        )
        db.add(ev)
        await db.flush()
        return ev

    async def prepare_application(
        self,
        *,
        user: User,
        application: Application,
        db: AsyncSession,
        resume_version_id: Optional[uuid.UUID] = None,
        cover_letter_id: Optional[uuid.UUID] = None,
        custom_answers: Optional[Dict[str, str]] = None,
    ) -> Application:
        """Prepare answers from verified user profile and inspect target URL without submitting."""
        prof_res = await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
        profile = prof_res.scalar_one_or_none()

        if resume_version_id:
            application.resume_version_id = resume_version_id
        if cover_letter_id:
            application.cover_letter_id = cover_letter_id

        cover_text = ""
        if application.cover_letter_id:
            cl_res = await db.execute(
                select(CoverLetter).where(
                    CoverLetter.id == application.cover_letter_id,
                    CoverLetter.user_id == user.id,
                )
            )
            cl = cl_res.scalar_one_or_none()
            if cl:
                cover_text = cl.content

        full_name = (profile.full_name if profile and profile.full_name else user.full_name).strip()
        name_parts = full_name.split(" ", 1)
        prepared_answers: Dict[str, Any] = {
            "full_name": full_name,
            "first_name": name_parts[0],
            "last_name": name_parts[1] if len(name_parts) > 1 else "",
            "email": profile.email if profile and profile.email else user.email,
            "phone": profile.phone if profile else "",
            "location": profile.location if profile else "",
            "linkedin_url": profile.linkedin_url if profile else "",
            "github_url": profile.github_url if profile else "",
            "portfolio_url": profile.portfolio_url if profile else "",
            "work_authorization": profile.work_authorization if profile else "",
            "requires_visa_sponsorship": (
                profile.requires_visa_sponsorship if profile else False
            ),
            "notice_period_days": profile.notice_period_days if profile else None,
            "cover_letter": cover_text,
        }
        if custom_answers:
            prepared_answers.update(custom_answers)

        inspection = await self.agent.inspect_form(application.application_url)
        prev_status = application.status
        application.automation_permitted = inspection.automation_permitted
        application.form_fields_snapshot = {
            "reason": inspection.reason,
            "captcha_detected": inspection.captcha_detected,
            "has_file_upload": inspection.has_file_upload,
            "fields": inspection.detected_fields,
        }
        application.prepared_answers = prepared_answers
        application.user_approved = False
        application.status = (
            "awaiting_approval" if inspection.automation_permitted else "manual_required"
        )

        await self.record_event(
            db,
            user_id=user.id,
            application_id=application.id,
            event_type="application_prepared",
            from_status=prev_status,
            to_status=application.status,
            details={
                "automation_permitted": inspection.automation_permitted,
                "reason": inspection.reason,
                "field_count": len(inspection.detected_fields),
            },
        )
        await db.commit()
        await db.refresh(application)
        return application

    async def approve_and_submit(
        self,
        *,
        user: User,
        application: Application,
        approved: bool,
        confirm_submission: bool,
        edited_answers: Optional[Dict[str, str]],
        db: AsyncSession,
    ) -> Application:
        """Enforce explicit human approval gate before any Playwright submission."""
        prev_status = application.status
        if edited_answers:
            merged = dict(application.prepared_answers or {})
            merged.update(edited_answers)
            application.prepared_answers = merged

        if not approved:
            application.user_approved = False
            application.status = "prepared"
            await self.record_event(
                db,
                user_id=user.id,
                application_id=application.id,
                event_type="approval_declined",
                from_status=prev_status,
                to_status=application.status,
                details={"approved": False},
            )
            await db.commit()
            await db.refresh(application)
            return application

        if not confirm_submission:
            application.user_approved = True
            application.approved_at = datetime.now(timezone.utc)
            application.status = "approved"
            await self.record_event(
                db,
                user_id=user.id,
                application_id=application.id,
                event_type="application_approved_pending_submit",
                from_status=prev_status,
                to_status="approved",
                details={"confirm_submission": False},
            )
            await db.commit()
            await db.refresh(application)
            return application

        # Explicit approval AND submission confirmation received
        application.user_approved = True
        application.approved_at = datetime.now(timezone.utc)

        resume_file_path: Optional[str] = None
        if application.resume_version_id:
            ver_res = await db.execute(
                select(ResumeVersion).where(
                    ResumeVersion.id == application.resume_version_id,
                    ResumeVersion.user_id == user.id,
                )
            )
            ver = ver_res.scalar_one_or_none()
            if ver:
                resume_file_path = ver.pdf_export_path or ver.docx_export_path
                if not resume_file_path:
                    r_res = await db.execute(select(Resume).where(Resume.id == ver.resume_id))
                    r_obj = r_res.scalar_one_or_none()
                    if r_obj:
                        resume_file_path = r_obj.file_path

        if not application.automation_permitted:
            application.status = "manual_required"
            await self.record_event(
                db,
                user_id=user.id,
                application_id=application.id,
                event_type="manual_submission_required",
                from_status=prev_status,
                to_status="manual_required",
                details={"reason": "Site does not permit automation; user has approved package."},
            )
            await db.commit()
            await db.refresh(application)
            return application

        result = await self.agent.fill_and_submit_approved(
            application_url=application.application_url,
            prepared_answers=application.prepared_answers,
            resume_file_path=resume_file_path,
            user_approved=True,
        )

        if result.submitted:
            application.status = "submitted"
            application.submitted_at = datetime.now(timezone.utc)
            application.confirmation_reference = result.confirmation_reference
            event_type = "application_submitted"
        else:
            application.status = "manual_required"
            event_type = "automation_halted_manual_required"

        await self.record_event(
            db,
            user_id=user.id,
            application_id=application.id,
            event_type=event_type,
            from_status=prev_status,
            to_status=application.status,
            details={
                "message": result.message,
                "confirmation_reference": result.confirmation_reference,
            },
        )
        await db.commit()
        await db.refresh(application)
        return application
