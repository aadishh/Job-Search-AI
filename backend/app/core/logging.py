"""Structured logging with secret redaction."""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict

SENSITIVE_KEY_PATTERN = re.compile(
    r"(api[_-]?key|token|secret|password|authorization|gemini_api_key)",
    re.IGNORECASE,
)


def redact_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return a shallow-redacted dictionary for safe log emission."""
    sanitized: Dict[str, Any] = {}
    for key, val in data.items():
        if SENSITIVE_KEY_PATTERN.search(str(key)):
            sanitized[key] = "[REDACTED]"
        elif isinstance(val, dict):
            sanitized[key] = redact_dict(val)
        else:
            sanitized[key] = val
    return sanitized


class JsonFormatter(logging.Formatter):
    """Emit structured JSON log lines."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra_meta = getattr(record, "meta", None)
        if isinstance(extra_meta, dict):
            payload["meta"] = redact_dict(extra_meta)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]


def get_logger(name: str) -> logging.Logger:
    """Retrieve a module logger."""
    return logging.getLogger(name)
