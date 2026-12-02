"""Tests for hybrid job matching, cover letters, assistant, and application approval gate."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.agents.application_agent import FormInspectionResult, SubmissionResult
from app.models.job import Job, JobSkill
from app.schemas.ai import CoverLetterOutputSchema, SemanticMatchOutputSchema
from tests.conftest import register_and_get_headers


@pytest.mark.asyncio
async def test_hybrid_matching_cover_letter_and_approval_gate(
    client: AsyncClient, db_session
) -> None:
    headers_a = await register_and_get_headers(client, email="match_a@example.com")
    headers_b = await register_and_get_headers(client, email="match_b@example.com")

    await client.put(
        "/api/v1/profile",
        headers=headers_a,
        json={
            "current_job_title": "Python Backend Engineer",
            "years_of_experience": 5.0,
            "location": "Berlin, Germany",
            "preferred_countries": ["Germany"],
            "work_mode_preference": "remote",
        },
    )
    for sk in ["python", "fastapi", "postgresql"]:
        await client.post(
            "/api/v1/profile/skills",
            headers=headers_a,
            json={"name": sk, "category": "technical"},
        )

    job = Job(
        external_id="gh-99",
        source="greenhouse",
        dedup_hash="hash-gh-99",
        title="Backend Python Engineer",
        company_name="EuroTech",
        description="Requires Python, FastAPI, Docker, and 3+ years experience.",
        min_years_experience=3.0,
        location="Berlin, Germany",
        country="Germany",
        remote_eligible=True,
        remote_type="remote",
        application_url="https://boards.greenhouse.io/eurotech/jobs/99",
    )
    db_session.add(job)
    await db_session.flush()
    db_session.add_all(
        [
            JobSkill(job_id=job.id, name="python", requirement_type="required"),
            JobSkill(job_id=job.id, name="fastapi", requirement_type="required"),
            JobSkill(job_id=job.id, name="docker", requirement_type="required"),
        ]
    )
    await db_session.commit()

    # 1. Hybrid Match
    with patch("app.api.routes.jobs.get_gemini_service") as mock_get_gem:
        mock_gem = AsyncMock()
        mock_gem.generate_structured = AsyncMock(
            return_value=SemanticMatchOutputSchema(
                semantic_alignment_score=85.0,
                reasons=["Strong Python and FastAPI match."],
                improvement_suggestions=["Highlight containerization with Docker."],
                analysis_notes="Strong backend alignment.",
            )
        )
        mock_get_gem.return_value = mock_gem

        m_resp = await client.post(f"/api/v1/jobs/{job.id}/match", headers=headers_a)
        assert m_resp.status_code == 200, m_resp.text
        m_data = m_resp.json()
        assert m_data["overall_score"] > 70.0
        assert "python" in m_data["matching_skills"]
        assert "docker" in m_data["missing_skills"]

    # 2. Cover Letter Generation + Edit + Export
    with patch("app.api.routes.cover_letters.get_gemini_service") as mock_cl_gem:
        mock_gem = AsyncMock()
        mock_gem.generate_structured = AsyncMock(
            return_value=CoverLetterOutputSchema(
                subject_line="Application for Backend Python Engineer",
                content="Dear EuroTech Team,\n\nI am excited to apply...",
                key_talking_points=["FastAPI", "PostgreSQL"],
            )
        )
        mock_cl_gem.return_value = mock_gem

        cl_resp = await client.post(
            "/api/v1/cover-letters/generate",
            headers=headers_a,
            json={"job_id": str(job.id), "tone": "professional"},
        )
        assert cl_resp.status_code == 201
        cl_id = cl_resp.json()["id"]

        # User B cannot access User A's cover letter
        cl_b = await client.get(f"/api/v1/cover-letters/{cl_id}", headers=headers_b)
        assert cl_b.status_code == 404

    # 3. Application Creation -> Prepare -> Explicit Approval Gate
    app_create = await client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={"job_id": str(job.id), "cover_letter_id": cl_id, "status": "saved"},
    )
    assert app_create.status_code == 201
    app_id = app_create.json()["id"]

    with patch("app.services.application_service.ApplicationAgent.inspect_form") as mock_inspect, patch(
        "app.services.application_service.ApplicationAgent.fill_and_submit_approved"
    ) as mock_submit:
        mock_inspect.return_value = FormInspectionResult(
            automation_permitted=True,
            reason="Supported Greenhouse fields found.",
            detected_fields=[{"tag": "input", "type": "email", "name": "email", "placeholder": ""}],
        )
        mock_submit.return_value = SubmissionResult(
            submitted=True,
            confirmation_reference="confirmed:https://boards.greenhouse.io/eurotech/thanks",
            message="Application submitted.",
        )

        # Prepare does NOT submit
        prep = await client.post(
            f"/api/v1/applications/{app_id}/prepare",
            headers=headers_a,
            json={},
        )
        assert prep.status_code == 200
        assert prep.json()["status"] == "awaiting_approval"
        assert prep.json()["user_approved"] is False
        assert mock_submit.call_count == 0

        # Declining approval does NOT submit
        decline = await client.post(
            f"/api/v1/applications/{app_id}/approve",
            headers=headers_a,
            json={"approved": False, "confirm_submission": False},
        )
        assert decline.status_code == 200
        assert decline.json()["status"] == "prepared"
        assert mock_submit.call_count == 0

        # Explicit approval AND confirm_submission submits
        approve = await client.post(
            f"/api/v1/applications/{app_id}/approve",
            headers=headers_a,
            json={"approved": True, "confirm_submission": True},
        )
        assert approve.status_code == 200
        assert approve.json()["status"] == "submitted"
        assert approve.json()["user_approved"] is True
        assert mock_submit.call_count == 1
        assert len(approve.json()["events"]) >= 4

    # User B cannot view User A's application
    app_b = await client.get(f"/api/v1/applications/{app_id}", headers=headers_b)
    assert app_b.status_code == 404

    # 4. Dashboard summary reflects User A's real stats
    dash = await client.get("/api/v1/dashboard/summary", headers=headers_a)
    assert dash.status_code == 200
    assert dash.json()["applications_submitted"] == 1
