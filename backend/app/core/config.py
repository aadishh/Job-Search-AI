"""Centralized application configuration loaded from environment variables."""

import json
import ssl
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[3]

_DEFAULT_ASYNC_DB = "postgresql+asyncpg://postgres:password@localhost:5432/jobagent"
_DEFAULT_SYNC_DB = "postgresql+psycopg2://postgres:password@localhost:5432/jobagent"
_DEFAULT_REDIS = "redis://localhost:6379/0"
_DEFAULT_CELERY_BACKEND = "redis://localhost:6379/1"


def _strip_query_param(url: str, key_to_remove: str) -> tuple[str, Optional[str]]:
    parsed = urlparse(url)
    params = parse_qsl(parsed.query, keep_blank_values=True)
    removed_val: Optional[str] = None
    kept = []
    for k, v in params:
        if k.lower() == key_to_remove.lower():
            removed_val = v
        else:
            kept.append((k, v))
    new_query = urlencode(kept)
    return urlunparse(parsed._replace(query=new_query)), removed_val


def _ensure_query_param(url: str, key: str, value: str) -> str:
    parsed = urlparse(url)
    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if key not in params:
        params[key] = value
    return urlunparse(parsed._replace(query=urlencode(params)))


class Settings(BaseSettings):
    """Application settings validated via Pydantic."""

    model_config = SettingsConfigDict(
        env_file=(str(_REPO_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "AI Job Search & Application Agent"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # Google Gemini API
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "text-embedding-004"
    GEMINI_TIMEOUT_SECONDS: int = 45
    GEMINI_MAX_RETRIES: int = 3

    # Database (supports local PostgreSQL, SQLite in tests, and Aiven PostgreSQL)
    DATABASE_URL: str = _DEFAULT_ASYNC_DB
    SYNC_DATABASE_URL: str = _DEFAULT_SYNC_DB
    AIVEN_CA_CERT_PATH: Optional[str] = None
    EMBEDDING_DIMENSION: int = 768

    # Redis / Aiven Valkey & Celery
    REDIS_URL: str = _DEFAULT_REDIS
    CELERY_BROKER_URL: str = _DEFAULT_REDIS
    CELERY_RESULT_BACKEND: str = _DEFAULT_CELERY_BACKEND

    # Security & Auth
    JWT_SECRET_KEY: str = "change-this-insecure-dev-secret-key-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS & Frontend
    FRONTEND_URL: str = "https://job-search-ai-jet.vercel.app"
    BACKEND_CORS_ORIGINS: Annotated[List[str], NoDecode] = [
        "https://job-search-ai-jet.vercel.app",
        "https://job-search-5hc6uujce-system-e22f.vercel.app",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Storage & Uploads
    UPLOAD_DIR: str = "./storage/uploads"
    EXPORT_DIR: str = "./storage/exports"
    MAX_UPLOAD_SIZE_MB: int = 10

    # Rate limiting & HTTP clients
    RATE_LIMIT_DEFAULT: str = "120/minute"
    JOB_FETCH_TIMEOUT_SECONDS: int = 20

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                return [str(v).strip() for v in parsed if str(v).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(v).strip() for v in value if str(v).strip()]
        return ["http://localhost:3000"]

    @property
    def ca_cert_file(self) -> Optional[Path]:
        if not self.AIVEN_CA_CERT_PATH:
            return None
        p = Path(self.AIVEN_CA_CERT_PATH)
        if p.exists():
            return p
        # Fallback when running locally on host with Docker path /app/certs/ca.pem
        if self.AIVEN_CA_CERT_PATH.startswith("/app/certs/"):
            local_ca = _REPO_ROOT / "infra" / "certs" / p.name
            if local_ca.exists():
                return local_ca
        return None

    @property
    def is_db_ssl_required(self) -> bool:
        lower = self.DATABASE_URL.lower()
        return (
            "sslmode=" in lower
            or "ssl=" in lower
            or "aivencloud.com" in lower
            or self.ca_cert_file is not None
        )

    @property
    def effective_async_database_url(self) -> str:
        """Normalize postgres:// or Aiven URIs for SQLAlchemy + asyncpg."""
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            url = "postgresql+asyncpg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url[len("postgresql://") :]

        if url.startswith("postgresql+asyncpg://"):
            # asyncpg rejects libpq's ?sslmode=... query parameter; SSL is configured via connect_args
            url, _ = _strip_query_param(url, "sslmode")
            url, _ = _strip_query_param(url, "ssl")
        return url

    @property
    def effective_sync_database_url(self) -> str:
        """Normalize or derive sync psycopg2 URL for Alembic migrations."""
        url = self.SYNC_DATABASE_URL.strip()
        if url == _DEFAULT_SYNC_DB and self.DATABASE_URL != _DEFAULT_ASYNC_DB:
            url = self.DATABASE_URL.strip()

        if url.startswith("postgresql+asyncpg://"):
            url = "postgresql+psycopg2://" + url[len("postgresql+asyncpg://") :]
        elif url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]

        if url.startswith("postgresql+psycopg2://"):
            url, ssl_val = _strip_query_param(url, "ssl")
            if self.ca_cert_file is not None:
                url = _ensure_query_param(url, "sslmode", "verify-full")
                url = _ensure_query_param(url, "sslrootcert", str(self.ca_cert_file))
            elif ssl_val or "aivencloud.com" in url.lower():
                url = _ensure_query_param(url, "sslmode", "require")
        return url

    def build_asyncpg_connect_args(self) -> Dict[str, Any]:
        """Build SSL connect_args for asyncpg when connecting to Aiven or TLS Postgres."""
        if not self.effective_async_database_url.startswith("postgresql+asyncpg://"):
            return {}
        if not self.is_db_ssl_required:
            return {}

        ca_file = self.ca_cert_file
        if ca_file is not None:
            ctx = ssl.create_default_context(cafile=str(ca_file))
            return {"ssl": ctx}

        # Encrypt TLS connection without requiring system CA (standard libpq sslmode=require behavior for Aiven)
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return {"ssl": ctx}

    def _normalize_redis_url(self, raw_url: str) -> str:
        url = raw_url.strip()
        if url.startswith("rediss://"):
            ca_file = self.ca_cert_file
            if ca_file is not None:
                url = _ensure_query_param(url, "ssl_cert_reqs", "CERT_REQUIRED")
                url = _ensure_query_param(url, "ssl_ca_certs", str(ca_file))
            else:
                url = _ensure_query_param(url, "ssl_cert_reqs", "CERT_NONE")
        return url

    @property
    def effective_redis_url(self) -> str:
        return self._normalize_redis_url(self.REDIS_URL)

    @property
    def effective_celery_broker_url(self) -> str:
        raw = self.CELERY_BROKER_URL
        if raw == _DEFAULT_REDIS and self.REDIS_URL != _DEFAULT_REDIS:
            raw = self.REDIS_URL
        return self._normalize_redis_url(raw)

    @property
    def effective_celery_result_backend(self) -> str:
        raw = self.CELERY_RESULT_BACKEND
        if raw == _DEFAULT_CELERY_BACKEND and self.REDIS_URL != _DEFAULT_REDIS:
            raw = self.REDIS_URL
        return self._normalize_redis_url(raw)

    def build_celery_ssl_options(self) -> Optional[Dict[str, Any]]:
        """Return Celery TLS options when using rediss:// (such as Aiven Valkey)."""
        if not (
            self.effective_celery_broker_url.startswith("rediss://")
            or self.effective_celery_result_backend.startswith("rediss://")
        ):
            return None
        ca_file = self.ca_cert_file
        if ca_file is not None:
            return {"ssl_cert_reqs": ssl.CERT_REQUIRED, "ssl_ca_certs": str(ca_file)}
        return {"ssl_cert_reqs": ssl.CERT_NONE}

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        raw = self.UPLOAD_DIR
        if raw.startswith("/app/storage/") and not Path("/app").exists():
            path = _BACKEND_DIR / "storage" / Path(raw).name
        else:
            path = Path(raw)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def export_path(self) -> Path:
        raw = self.EXPORT_DIR
        if raw.startswith("/app/storage/") and not Path("/app").exists():
            path = _BACKEND_DIR / "storage" / Path(raw).name
        else:
            path = Path(raw)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
