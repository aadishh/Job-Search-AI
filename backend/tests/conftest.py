"""Shared pytest fixtures using isolated async SQLite and temporary storage."""

import os
import tempfile
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Configure isolated test environment BEFORE importing app modules
_TEST_TMP = Path(tempfile.mkdtemp(prefix="jobagent_test_"))
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_TMP / 'test.db'}"
os.environ["SYNC_DATABASE_URL"] = f"sqlite:///{_TEST_TMP / 'test.db'}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-with-at-least-32-characters-1234"
os.environ["UPLOAD_DIR"] = str(_TEST_TMP / "uploads")
os.environ["EXPORT_DIR"] = str(_TEST_TMP / "exports")
os.environ["GEMINI_API_KEY"] = "test-mocked-gemini-key"
os.environ["GEMINI_MODEL"] = "gemini-2.5-flash"

from app.core.config import get_settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import get_db  # noqa: E402
import app.models  # noqa: F401, E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    get_settings.cache_clear()
    engine = create_async_engine(os.environ["DATABASE_URL"], echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


async def register_and_get_headers(
    client: AsyncClient,
    email: str = "alice@example.com",
    password: str = "StrongPass123!",
    full_name: str = "Alice Tester",
) -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
