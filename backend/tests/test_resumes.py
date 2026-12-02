"""Tests for resume upload, PDF/DOCX extraction, mocked Gemini parsing, customization, and isolation."""

import io
from unittest.mock import AsyncMock, patch

import pytest
from docx import Document as DocxDocument
from httpx import AsyncClient
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.schemas.ai import CustomizedResumeContentSchema, ParsedExperience, ParsedResumeSchema
from tests.conftest import register_and_get_headers


def _make_docx_bytes(text: str) -> bytes:
    doc = DocxDocument()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pdf_bytes(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


@pytest.mark.asyncio
async def test_resume_upload_docx_pdf_parsing_and_isolation(client: AsyncClient) -> None:
    headers_a = await register_and_get_headers(client, email="res_a@example.com")
    headers_b = await register_and_get_headers(client, email="res_b@example.com")

    parsed_mock = ParsedResumeSchema(
        full_name="Alice Tester",
        email="res_a@example.com",
        years_of_experience=4.0,
        technical_skills=["Python", "FastAPI", "PostgreSQL"],
        experiences=[
            ParsedExperience(
                company_name="Acme Corp",
                job_title="Backend Engineer",
                start_date="2022-01",
                is_current=True,
                achievements=["Built FastAPI microservices"],
            )
        ],
    )

    with patch("app.api.routes.resumes.get_gemini_service") as mock_get_gem:
        mock_gem = AsyncMock()
        mock_gem.generate_structured = AsyncMock(return_value=parsed_mock)
        mock_gem.generate_embedding = AsyncMock(return_value=[0.1] * 768)
        mock_get_gem.return_value = mock_gem

        docx_bytes = _make_docx_bytes("Alice Tester - Backend Engineer - Python FastAPI PostgreSQL")
        up_docx = await client.post(
            "/api/v1/resumes/upload",
            headers=headers_a,
            files={
                "file": (
                    "alice_resume.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"title": "Main DOCX Resume", "is_primary": "true"},
        )
        assert up_docx.status_code == 201, up_docx.text
        resume_id = up_docx.json()["id"]
        assert up_docx.json()["parse_status"] == "completed"
        assert up_docx.json()["parsed_data"]["technical_skills"] == [
            "Python",
            "FastAPI",
            "PostgreSQL",
        ]

        # PDF upload also succeeds
        pdf_bytes = _make_pdf_bytes("Alice Tester Python FastAPI Resume")
        up_pdf = await client.post(
            "/api/v1/resumes/upload",
            headers=headers_a,
            files={"file": ("alice_resume.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_pdf.status_code == 201

    # Invalid file extension rejected
    bad_up = await client.post(
        "/api/v1/resumes/upload",
        headers=headers_a,
        files={"file": ("evil.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # Sync parsed data to profile
    sync_resp = await client.post(f"/api/v1/resumes/{resume_id}/sync-profile", headers=headers_a)
    assert sync_resp.status_code == 200
    assert sync_resp.json()["added_skills"] >= 3

    # User B cannot access or delete User A's resume
    get_b = await client.get(f"/api/v1/resumes/{resume_id}", headers=headers_b)
    assert get_b.status_code == 404
    del_b = await client.delete(f"/api/v1/resumes/{resume_id}", headers=headers_b)
    assert del_b.status_code == 404


@pytest.mark.asyncio
async def test_resume_customization_preserves_original_and_exports(
    client: AsyncClient, db_session
) -> None:
    from app.models.job import Job

    headers = await register_and_get_headers(client, email="cust@example.com")
    job = Job(
        external_id="j-cust-1",
        source="remotive",
        dedup_hash="hash-cust-1",
        title="Senior FastAPI Engineer",
        company_name="TechFlow",
        description="Looking for Python, FastAPI, PostgreSQL, and Docker.",
        application_url="https://boards.greenhouse.io/techflow/jobs/1",
        remote_eligible=True,
        remote_type="remote",
    )
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)

    parsed_mock = ParsedResumeSchema(
        full_name="Alice Tester",
        technical_skills=["Python", "FastAPI"],
        experiences=[
            ParsedExperience(
                company_name="Acme Corp",
                job_title="Backend Engineer",
                achievements=["Built APIs"],
            )
        ],
    )
    custom_mock = CustomizedResumeContentSchema(
        professional_summary="Backend Engineer specializing in Python and FastAPI.",
        highlighted_skills=["Python", "FastAPI"],
        tailored_experiences=[
            ParsedExperience(
                company_name="Acme Corp",
                job_title="Backend Engineer",
                achievements=["Architected scalable FastAPI services"],
            ),
            # Attempted hallucinated company must be filtered out by ResumeCustomizerService!
            ParsedExperience(
                company_name="Fabricated Corp",
                job_title="CTO",
                achievements=["Invented everything"],
            ),
        ],
        ats_keywords_matched=["Python", "FastAPI", "PostgreSQL"],
        customization_notes="Emphasized FastAPI backend delivery.",
    )

    with patch("app.api.routes.resumes.get_gemini_service") as mock_get_gem:
        mock_gem = AsyncMock()
        mock_gem.generate_structured = AsyncMock(side_effect=[parsed_mock, custom_mock])
        mock_gem.generate_embedding = AsyncMock(return_value=None)
        mock_get_gem.return_value = mock_gem

        up = await client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": ("cv.docx", _make_docx_bytes("Alice Tester Acme Corp"), "application/octet-stream")},
        )
        resume_id = up.json()["id"]

        cust = await client.post(
            f"/api/v1/resumes/{resume_id}/customize",
            headers=headers,
            json={"job_id": str(job.id)},
        )
        assert cust.status_code == 201, cust.text
        ver = cust.json()
        companies = [e["company_name"] for e in ver["content_json"]["tailored_experiences"]]
        assert companies == ["Acme Corp"]
        assert "Fabricated Corp" not in companies

        # Compare and Export PDF & DOCX
        cmp_resp = await client.get(f"/api/v1/resumes/versions/{ver['id']}/compare", headers=headers)
        assert cmp_resp.status_code == 200
        pdf_resp = await client.get(f"/api/v1/resumes/versions/{ver['id']}/export/pdf", headers=headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        docx_resp = await client.get(f"/api/v1/resumes/versions/{ver['id']}/export/docx", headers=headers)
        assert docx_resp.status_code == 200
