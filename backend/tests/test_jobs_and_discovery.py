"""Tests for job source adapters, normalization, deduplication, and job search filters."""

import pytest
import respx
from httpx import AsyncClient, Response

from app.integrations.base import detect_international_explicit
from tests.conftest import register_and_get_headers


@pytest.mark.asyncio
@respx.mock
async def test_job_discovery_normalization_and_deduplication(client: AsyncClient) -> None:
    headers = await register_and_get_headers(client, email="jobs@example.com")

    respx.get("https://remotive.com/api/remote-jobs").mock(
        return_value=Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 101,
                        "title": "Senior Python Developer",
                        "company_name": "CloudScale",
                        "candidate_required_location": "Germany",
                        "description": "<p>Build FastAPI and PostgreSQL backends.</p>",
                        "url": "https://example.com/jobs/101",
                        "tags": ["python", "fastapi"],
                        "publication_date": "2026-11-20T10:00:00",
                    }
                ]
            },
        )
    )
    respx.get("https://www.arbeitnow.com/api/job-board-api").mock(
        return_value=Response(
            200,
            json={
                "data": [
                    # Duplicate of Remotive job above (same title, company, url)
                    {
                        "slug": "senior-python-cloudscale",
                        "title": "Senior Python Developer",
                        "company_name": "CloudScale",
                        "location": "Berlin, Germany",
                        "remote": True,
                        "description": "<p>Build FastAPI services.</p>",
                        "url": "https://example.com/jobs/101",
                        "tags": ["python"],
                    },
                    {
                        "slug": "ai-engineer-berlin",
                        "title": "AI Engineer",
                        "company_name": "BerlinLabs",
                        "location": "Berlin, Germany",
                        "remote": False,
                        "description": "<p>PyTorch and Gemini APIs. Open to international applicants worldwide.</p>",
                        "url": "https://example.com/jobs/202",
                        "tags": ["pytorch"],
                    },
                ]
            },
        )
    )

    disc = await client.post(
        "/api/v1/jobs/discover",
        headers=headers,
        json={"query": "", "sources": ["remotive", "arbeitnow"], "limit_per_source": 10},
    )
    assert disc.status_code == 200, disc.text
    summary = disc.json()
    assert summary["fetched_count"] == 3
    assert summary["created_count"] == 2
    assert summary["duplicate_count"] == 1

    # Running discovery again must skip all 2 as DB duplicates
    disc2 = await client.post(
        "/api/v1/jobs/discover",
        headers=headers,
        json={"query": "", "sources": ["remotive", "arbeitnow"], "limit_per_source": 10},
    )
    assert disc2.json()["created_count"] == 0
    assert disc2.json()["duplicate_count"] == 3

    # Search filtering
    search_remote = await client.get(
        "/api/v1/jobs?remote_only=true&country=Germany", headers=headers
    )
    assert search_remote.status_code == 200
    assert search_remote.json()["total"] == 1
    assert search_remote.json()["items"][0]["title"] == "Senior Python Developer"
    assert search_remote.json()["items"][0]["international_applicants_explicit"] is False

    search_ai = await client.get("/api/v1/jobs?query=AI%20Engineer", headers=headers)
    assert search_ai.json()["items"][0]["international_applicants_explicit"] is True


def test_conservative_international_detection() -> None:
    assert detect_international_explicit("Remote in US only") is False
    assert detect_international_explicit("Work from anywhere worldwide") is True
