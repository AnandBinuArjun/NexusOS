from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|secret|token|authorization|api_key|apikey|cookie|ssn|credential|private_key)",
    re.IGNORECASE,
)
EMAIL_PATTERN = re.compile(r"\b([A-Za-z0-9._%+-]{1,2})[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def redact_value(value: Any, *, redact_emails: bool = False) -> Any:
    """Recursively redact secrets and optionally partially mask email addresses."""
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            if SENSITIVE_KEY_PATTERN.search(str(k)):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = redact_value(v, redact_emails=redact_emails)
        return sanitized
    if isinstance(value, list):
        return [redact_value(item, redact_emails=redact_emails) for item in value]
    if isinstance(value, str) and redact_emails:
        return EMAIL_PATTERN.sub(r"\1***@\2", value)
    return value


class StructuredJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_value(record.getMessage(), redact_emails=False),
        }
        for attr in ("correlation_id", "tenant_id", "actor_id", "method", "path", "status_code", "duration_ms"):
            if hasattr(record, attr):
                payload[attr] = getattr(record, attr)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger("nexusos")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        root.addHandler(handler)
    root.propagate = False
