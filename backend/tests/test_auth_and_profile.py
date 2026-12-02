"""Health check and authentication tests."""

import pytest
from httpx import AsyncClient

from tests.conftest import register_and_get_headers


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_login_refresh_and_me(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "user1@example.com",
            "password": "SecurePassword1!",
            "full_name": "User One",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["email"] == "user1@example.com"
    refresh_token = data["tokens"]["refresh_token"]

    # Duplicate email rejected
    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "user1@example.com",
            "password": "SecurePassword1!",
            "full_name": "User One",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "user1@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login
    good_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "user1@example.com", "password": "SecurePassword1!"},
    )
    assert good_login.status_code == 200
    access = good_login.json()["tokens"]["access_token"]

    # Authenticated /me
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "User One"

    # Refresh token
    ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert ref.status_code == 200
    assert "access_token" in ref.json()


@pytest.mark.asyncio
async def test_profile_crud_and_isolation(client: AsyncClient) -> None:
    headers_a = await register_and_get_headers(client, email="a@example.com", full_name="User A")
    headers_b = await register_and_get_headers(client, email="b@example.com", full_name="User B")

    upd = await client.put(
        "/api/v1/profile",
        headers=headers_a,
        json={
            "current_job_title": "Backend Engineer",
            "years_of_experience": 5,
            "preferred_countries": ["Germany"],
            "work_mode_preference": "remote",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["current_job_title"] == "Backend Engineer"

    sk = await client.post(
        "/api/v1/profile/skills",
        headers=headers_a,
        json={"name": "Python", "category": "technical"},
    )
    assert sk.status_code == 201
    skill_id = sk.json()["id"]

    # User B cannot delete User A's skill
    del_b = await client.delete(f"/api/v1/profile/skills/{skill_id}", headers=headers_b)
    assert del_b.status_code == 404

    # User B's profile remains separate
    prof_b = await client.get("/api/v1/profile", headers=headers_b)
    assert prof_b.status_code == 200
    assert prof_b.json()["profile"]["current_job_title"] is None
    assert len(prof_b.json()["skills"]) == 0
