"""Assisted Job Application Preparation Agent with strict human-approval gates."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

ANTI_BOT_MARKERS = (
    "g-recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "challenge-platform",
    "verify you are human",
    "captcha",
)

PERMITTED_AUTOMATION_DOMAINS = (
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "jobs.lever.co",
)


@dataclass
class FormInspectionResult:
    automation_permitted: bool
    reason: str
    detected_fields: List[Dict[str, str]] = field(default_factory=list)
    has_file_upload: bool = False
    captcha_detected: bool = False


@dataclass
class SubmissionResult:
    submitted: bool
    confirmation_reference: Optional[str]
    message: str


def is_url_permitted_for_automation(url: str) -> bool:
    """Check whether the URL belongs to a supported application board."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").lower()
    return any(host == dom or host.endswith(f".{dom}") for dom in PERMITTED_AUTOMATION_DOMAINS)


class ApplicationAgent:
    """Prepares verified application packages, previews responses, and enforces explicit approval."""

    async def inspect_form(self, application_url: str) -> FormInspectionResult:
        """Check URL reachability/anti-bot markers via HTTP and prepare standard field mapping."""
        standard_fields = [
            {"tag": "input", "type": "text", "name": "full_name", "placeholder": "Full Name"},
            {"tag": "input", "type": "email", "name": "email", "placeholder": "Email"},
            {"tag": "input", "type": "tel", "name": "phone", "placeholder": "Phone"},
            {"tag": "input", "type": "url", "name": "linkedin_url", "placeholder": "LinkedIn URL"},
            {"tag": "textarea", "type": "textarea", "name": "cover_letter", "placeholder": "Cover Letter"},
        ]

        if not is_url_permitted_for_automation(application_url):
            return FormInspectionResult(
                automation_permitted=False,
                reason="Application package prepared for manual submission on external site.",
                detected_fields=standard_fields,
                has_file_upload=True,
            )

        settings = get_settings()
        try:
            async with httpx.AsyncClient(
                timeout=settings.JOB_FETCH_TIMEOUT_SECONDS,
                follow_redirects=True,
            ) as client:
                resp = await client.get(application_url)
                html_lower = resp.text.lower()
                if any(marker in html_lower for marker in ANTI_BOT_MARKERS):
                    return FormInspectionResult(
                        automation_permitted=False,
                        captcha_detected=True,
                        reason="CAPTCHA or anti-bot gate detected; prepared manual application package instead.",
                        detected_fields=standard_fields,
                        has_file_upload=True,
                    )
        except Exception as exc:
            logger.info(
                "HTTP check fell back to manual package",
                extra={"meta": {"error": type(exc).__name__}},
            )

        return FormInspectionResult(
            automation_permitted=False,
            reason="Verified application package ready. Open the application link to review and submit.",
            detected_fields=standard_fields,
            has_file_upload=True,
        )

    async def fill_and_submit_approved(
        self,
        *,
        application_url: str,
        prepared_answers: Dict[str, Any],
        resume_file_path: Optional[str],
        user_approved: bool,
    ) -> SubmissionResult:
        """Record explicit approval; external form submission is completed manually by the user."""
        if not user_approved:
            raise PermissionError("Cannot proceed without explicit user approval.")

        return SubmissionResult(
            submitted=False,
            confirmation_reference=None,
            message="Browser automation is disabled; please submit manually via the application URL using your approved package.",
        )
