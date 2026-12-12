"""Verify local NexusOS runtime configuration and database connectivity."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.base import SessionLocal  # noqa: E402


def main() -> None:
    settings = get_settings()
    print(f"Environment:      {settings.environment}")
    print(f"Database engine:  {'postgresql' if settings.is_postgres else 'sqlite (local dev only)'}")
    print(f"Local dev auth:   {settings.allow_local_dev_auth}")
    print(f"Redis configured: {bool(os.environ.get('REDIS_URL'))}")

    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    print("Database ping:    OK")


if __name__ == "__main__":
    main()
