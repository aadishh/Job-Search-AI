"""Playwright-based Job Application Assistance Agent with strict safety and human-approval gates."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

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
    "localhost",
    "127.0.0.1",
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
    """Only allow Playwright form automation on explicitly permitted domains."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").lower()
    return any(host == dom or host.endswith(f".{dom}") for dom in PERMITTED_AUTOMATION_DOMAINS)


class ApplicationAgent:
    """Inspects supported job application forms, prepares previews, and submits ONLY after explicit approval."""

    async def inspect_form(self, application_url: str) -> FormInspectionResult:
        """Open application URL read-only with Playwright to detect supported fields and anti-bot gates."""
        if not is_url_permitted_for_automation(application_url):
            return FormInspectionResult(
                automation_permitted=False,
                reason="Domain is not enabled for automated form filling; manual application package prepared.",
            )

        settings = get_settings()
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return FormInspectionResult(
                automation_permitted=False,
                reason="Playwright runtime is unavailable; manual application package prepared.",
            )

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=settings.PLAYWRIGHT_HEADLESS)
                context = await browser.new_context()
                page = await context.new_page()
                page.set_default_timeout(settings.PLAYWRIGHT_TIMEOUT_MS)

                await page.goto(application_url, wait_until="domcontentloaded")
                html_lower = (await page.content()).lower()

                if any(marker in html_lower for marker in ANTI_BOT_MARKERS):
                    await browser.close()
                    return FormInspectionResult(
                        automation_permitted=False,
                        captcha_detected=True,
                        reason="CAPTCHA or anti-bot gate detected; automation stopped for manual user completion.",
                    )

                fields: List[Dict[str, str]] = []
                has_file_upload = False
                inputs = await page.query_selector_all("input, textarea, select")
                for el in inputs[:60]:
                    tag = await el.evaluate("el => el.tagName.toLowerCase()")
                    input_type = (await el.get_attribute("type")) or ("textarea" if tag == "textarea" else "text")
                    name = (await el.get_attribute("name")) or (await el.get_attribute("id")) or ""
                    placeholder = (await el.get_attribute("placeholder")) or ""
                    if input_type == "file":
                        has_file_upload = True
                    if input_type not in {"hidden", "submit", "button"} and (name or placeholder):
                        fields.append(
                            {
                                "tag": tag,
                                "type": input_type,
                                "name": name,
                                "placeholder": placeholder,
                            }
                        )

                await browser.close()
                return FormInspectionResult(
                    automation_permitted=bool(fields),
                    reason="Supported form fields detected." if fields else "No standard form fields found.",
                    detected_fields=fields,
                    has_file_upload=has_file_upload,
                )
        except Exception as exc:
            logger.warning(
                "Playwright form inspection failed",
                extra={"meta": {"error": str(exc)}},
            )
            return FormInspectionResult(
                automation_permitted=False,
                reason=f"Could not inspect form automatically ({type(exc).__name__}); manual package prepared.",
            )

    async def fill_and_submit_approved(
        self,
        *,
        application_url: str,
        prepared_answers: Dict[str, Any],
        resume_file_path: Optional[str],
        user_approved: bool,
    ) -> SubmissionResult:
        """Fill and submit a form ONLY when explicit user approval is True."""
        if not user_approved:
            raise PermissionError("Cannot submit job application without explicit user approval.")

        if not is_url_permitted_for_automation(application_url):
            return SubmissionResult(
                submitted=False,
                confirmation_reference=None,
                message="Automation is not permitted on this URL; please submit manually using the prepared package.",
            )

        settings = get_settings()
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return SubmissionResult(
                submitted=False,
                confirmation_reference=None,
                message="Playwright runtime is unavailable; please submit manually.",
            )

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=settings.PLAYWRIGHT_HEADLESS)
                context = await browser.new_context()
                page = await context.new_page()
                page.set_default_timeout(settings.PLAYWRIGHT_TIMEOUT_MS)

                await page.goto(application_url, wait_until="domcontentloaded")
                html_lower = (await page.content()).lower()
                if any(marker in html_lower for marker in ANTI_BOT_MARKERS):
                    await browser.close()
                    return SubmissionResult(
                        submitted=False,
                        confirmation_reference=None,
                        message="CAPTCHA or anti-bot gate appeared; stopped without submitting.",
                    )

                # Fill standard fields matching prepared answers
                field_map = {
                    "first_name": prepared_answers.get("first_name", ""),
                    "last_name": prepared_answers.get("last_name", ""),
                    "name": prepared_answers.get("full_name", ""),
                    "email": prepared_answers.get("email", ""),
                    "phone": prepared_answers.get("phone", ""),
                    "location": prepared_answers.get("location", ""),
                    "linkedin": prepared_answers.get("linkedin_url", ""),
                    "github": prepared_answers.get("github_url", ""),
                    "portfolio": prepared_answers.get("portfolio_url", ""),
                    "cover_letter": prepared_answers.get("cover_letter", ""),
                }

                for key, val in field_map.items():
                    if not val:
                        continue
                    selector = f'input[name*="{key}" i], textarea[name*="{key}" i], input[id*="{key}" i]'
                    loc = page.locator(selector).first
                    if await loc.count() > 0 and await loc.is_visible():
                        await loc.fill(str(val))

                if resume_file_path:
                    file_input = page.locator('input[type="file"]').first
                    if await file_input.count() > 0:
                        await file_input.set_input_files(resume_file_path)

                submit_btn = page.locator(
                    'button[type="submit"], input[type="submit"]'
                ).first
                if await submit_btn.count() == 0:
                    await browser.close()
                    return SubmissionResult(
                        submitted=False,
                        confirmation_reference=None,
                        message="Submit button not detected cleanly; manual completion required.",
                    )

                prev_url = page.url
                await submit_btn.click()
                await page.wait_for_load_state("domcontentloaded", timeout=10000)
                after_text = (await page.inner_text("body")).lower()
                after_url = page.url
                await browser.close()

                confirmed = (
                    after_url != prev_url
                    or any(
                        kw in after_text
                        for kw in ("thank you", "application received", "submitted", "confirmation")
                    )
                )
                if not confirmed:
                    return SubmissionResult(
                        submitted=False,
                        confirmation_reference=None,
                        message="No reliable confirmation received after click; verify manually before marking submitted.",
                    )
                return SubmissionResult(
                    submitted=True,
                    confirmation_reference=f"confirmed:{after_url}",
                    message="Application submitted and confirmation observed.",
                )
        except Exception as exc:
            return SubmissionResult(
                submitted=False,
                confirmation_reference=None,
                message=f"Automated submission halted ({type(exc).__name__}); complete manually.",
            )
