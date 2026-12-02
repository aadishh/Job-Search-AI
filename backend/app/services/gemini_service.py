"""Centralized Google Gemini API service layer using the official google-genai SDK."""

import asyncio
import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.models.application import AgentRun

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiServiceError(Exception):
    """Raised when Gemini API fails after retries or returns unrecoverable output."""


class GeminiNotConfiguredError(GeminiServiceError):
    """Raised when GEMINI_API_KEY is missing."""


def wrap_untrusted_text(label: str, raw_text: str, max_chars: int = 24000) -> str:
    """Safely delimit untrusted external text (e.g., job descriptions) to mitigate prompt injection."""
    cleaned = (raw_text or "")[:max_chars]
    return (
        f"<UNTRUSTED_{label.upper()}_DATA>\n"
        f"{cleaned}\n"
        f"</UNTRUSTED_{label.upper()}_DATA>"
    )


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text


class GeminiService:
    """Reusable, provider-isolated wrapper around the official Google Gen AI SDK."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        client: Optional[Any] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._client = client
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._cache_ttl_seconds = 900

    @property
    def model_name(self) -> str:
        return self.settings.GEMINI_MODEL

    @property
    def embedding_model_name(self) -> str:
        return self.settings.GEMINI_EMBEDDING_MODEL

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        api_key = (self.settings.GEMINI_API_KEY or "").strip()
        if not api_key or api_key == "your_gemini_api_key":
            raise GeminiNotConfiguredError(
                "GEMINI_API_KEY is not configured. Set a valid key in environment variables."
            )
        self._client = genai.Client(api_key=api_key)
        return self._client

    def _cache_key(self, kind: str, model: str, system_prompt: str, user_prompt: str) -> str:
        digest = hashlib.sha256(
            f"{kind}|{model}|{system_prompt}|{user_prompt}".encode("utf-8")
        ).hexdigest()
        return digest

    def _get_cached(self, key: str) -> Optional[Any]:
        entry = self._cache.get(key)
        if not entry:
            return None
        expires_at, val = entry
        if time.monotonic() > expires_at:
            self._cache.pop(key, None)
            return None
        return val

    def _set_cached(self, key: str, value: Any) -> None:
        if len(self._cache) > 512:
            # Evict oldest entries cleanly
            oldest = sorted(self._cache.items(), key=lambda kv: kv[1][0])[:128]
            for k, _ in oldest:
                self._cache.pop(k, None)
        self._cache[key] = (time.monotonic() + self._cache_ttl_seconds, value)

    @staticmethod
    def _extract_usage(response: Any) -> Dict[str, int]:
        usage = getattr(response, "usage_metadata", None)
        if usage is None:
            return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        prompt_t = int(getattr(usage, "prompt_token_count", 0) or 0)
        cand_t = int(getattr(usage, "candidates_token_count", 0) or 0)
        total_t = int(getattr(usage, "total_token_count", prompt_t + cand_t) or 0)
        return {
            "prompt_tokens": prompt_t,
            "completion_tokens": cand_t,
            "total_tokens": total_t,
        }

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        msg = str(exc).lower()
        retry_markers = (
            "429",
            "rate limit",
            "resource_exhausted",
            "quota",
            "503",
            "500",
            "timeout",
            "timed out",
            "unavailable",
            "connection",
        )
        return any(marker in msg for marker in retry_markers)

    async def _record_run(
        self,
        db: Optional[AsyncSession],
        *,
        user_id: Optional[uuid.UUID],
        agent_name: str,
        task_type: str,
        status: str,
        usage: Dict[str, int],
        duration_ms: int,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if db is None:
            return
        try:
            run = AgentRun(
                user_id=user_id,
                agent_name=agent_name,
                task_type=task_type,
                status=status,
                model_name=self.model_name,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                total_tokens=usage.get("total_tokens", 0),
                duration_ms=duration_ms,
                run_metadata=metadata or {},
                error_message=error_message[:500] if error_message else None,
                completed_at=datetime.now(timezone.utc),
            )
            db.add(run)
            await db.flush()
        except Exception as log_exc:  # pragma: no cover
            logger.warning(
                "Failed to persist AgentRun telemetry",
                extra={"meta": {"error": str(log_exc)}},
            )

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        task_type: str = "structured_generation",
        agent_name: str = "gemini_service",
        user_id: Optional[uuid.UUID] = None,
        db: Optional[AsyncSession] = None,
        temperature: float = 0.2,
        use_cache: bool = True,
    ) -> T:
        """Generate structured JSON from Gemini and validate it with a Pydantic schema."""
        cache_key = self._cache_key(
            f"structured:{response_schema.__name__}", self.model_name, system_prompt, user_prompt
        )
        if use_cache:
            cached = self._get_cached(cache_key)
            if cached is not None:
                logger.info(
                    "Gemini cache hit",
                    extra={"meta": {"task_type": task_type, "schema": response_schema.__name__}},
                )
                return cached  # type: ignore[return-value]

        client = self._get_client()
        max_retries = max(1, self.settings.GEMINI_MAX_RETRIES)
        timeout_seconds = max(5, self.settings.GEMINI_TIMEOUT_SECONDS)

        last_error: Optional[Exception] = None
        start_time = time.monotonic()

        for attempt in range(1, max_retries + 1):
            try:
                config = types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                )

                def _call() -> Any:
                    return client.models.generate_content(
                        model=self.model_name,
                        contents=user_prompt,
                        config=config,
                    )

                response = await asyncio.wait_for(
                    asyncio.to_thread(_call),
                    timeout=timeout_seconds,
                )
                usage = self._extract_usage(response)
                duration_ms = int((time.monotonic() - start_time) * 1000)

                parsed_obj = getattr(response, "parsed", None)
                if isinstance(parsed_obj, response_schema):
                    validated = parsed_obj
                else:
                    raw_text = getattr(response, "text", None) or ""
                    cleaned = _strip_json_fences(raw_text)
                    data = json.loads(cleaned)
                    validated = response_schema.model_validate(data)

                logger.info(
                    "Gemini structured request succeeded",
                    extra={
                        "meta": {
                            "task_type": task_type,
                            "model": self.model_name,
                            "attempt": attempt,
                            "duration_ms": duration_ms,
                            **usage,
                        }
                    },
                )
                await self._record_run(
                    db,
                    user_id=user_id,
                    agent_name=agent_name,
                    task_type=task_type,
                    status="completed",
                    usage=usage,
                    duration_ms=duration_ms,
                    metadata={"schema": response_schema.__name__, "attempt": attempt},
                )
                if use_cache:
                    self._set_cached(cache_key, validated)
                return validated

            except (json.JSONDecodeError, ValidationError) as val_exc:
                last_error = val_exc
                logger.warning(
                    "Gemini returned malformed structured JSON",
                    extra={
                        "meta": {
                            "task_type": task_type,
                            "attempt": attempt,
                            "error": str(val_exc),
                        }
                    },
                )
                if attempt >= max_retries:
                    break
                await asyncio.sleep(min(2**attempt, 8))

            except asyncio.TimeoutError as timeout_exc:
                last_error = timeout_exc
                logger.warning(
                    "Gemini request timed out",
                    extra={"meta": {"task_type": task_type, "attempt": attempt}},
                )
                if attempt >= max_retries:
                    break
                await asyncio.sleep(min(2**attempt, 8))

            except Exception as exc:
                last_error = exc
                retryable = self._is_retryable_error(exc)
                logger.warning(
                    "Gemini API call failed",
                    extra={
                        "meta": {
                            "task_type": task_type,
                            "attempt": attempt,
                            "retryable": retryable,
                            "error_type": type(exc).__name__,
                        }
                    },
                )
                if not retryable or attempt >= max_retries:
                    break
                await asyncio.sleep(min(2**attempt, 10))

        duration_ms = int((time.monotonic() - start_time) * 1000)
        await self._record_run(
            db,
            user_id=user_id,
            agent_name=agent_name,
            task_type=task_type,
            status="failed",
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            duration_ms=duration_ms,
            error_message=str(last_error),
        )
        raise GeminiServiceError(f"Gemini request failed for {task_type}: {last_error}")

    async def generate_embedding(self, text: str) -> Optional[List[float]]:
        """Generate a normalized embedding vector using Gemini embedding model."""
        cleaned = (text or "").strip()
        if not cleaned:
            return None
        cache_key = self._cache_key("embed", self.embedding_model_name, "", cleaned[:8000])
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        try:
            client = self._get_client()
        except GeminiNotConfiguredError:
            return None

        try:
            def _call() -> Any:
                return client.models.embed_content(
                    model=self.embedding_model_name,
                    contents=cleaned[:8000],
                )

            response = await asyncio.wait_for(
                asyncio.to_thread(_call),
                timeout=self.settings.GEMINI_TIMEOUT_SECONDS,
            )
            embeddings = getattr(response, "embeddings", None)
            if embeddings and len(embeddings) > 0:
                values = list(getattr(embeddings[0], "values", []) or [])
                if values:
                    self._set_cached(cache_key, values)
                    return values
        except Exception as exc:
            logger.warning(
                "Gemini embedding generation failed",
                extra={"meta": {"error_type": type(exc).__name__}},
            )
        return None


_gemini_service_singleton: Optional[GeminiService] = None


def get_gemini_service() -> GeminiService:
    """Return shared GeminiService instance."""
    global _gemini_service_singleton
    if _gemini_service_singleton is None:
        _gemini_service_singleton = GeminiService()
    return _gemini_service_singleton
