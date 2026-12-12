from __future__ import annotations

import base64
import json
from datetime import datetime
from typing import Any


def encode_cursor(created_at: datetime, record_id: str) -> str:
    raw = json.dumps({"ts": created_at.isoformat(), "id": record_id}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, str]:
    padded = cursor + "=" * ((4 - len(cursor) % 4) % 4)
    try:
        data: dict[str, Any] = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        return datetime.fromisoformat(str(data["ts"])), str(data["id"])
    except Exception as exc:
        raise ValueError("Invalid pagination cursor.") from exc
