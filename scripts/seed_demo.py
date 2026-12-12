"""Idempotent local/test synthetic demo data seed wrapper.

Strictly refuses to run when ENVIRONMENT is 'staging' or 'production'.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))


def main() -> None:
    env = os.environ.get("ENVIRONMENT", "local").strip().lower()
    if env not in {"local", "test"}:
        print(
            f"REFUSED: Synthetic demo seeding is disabled when ENVIRONMENT='{env}'.",
            file=sys.stderr,
        )
        sys.exit(1)

    from app.db.base import Base, SessionLocal, engine
    from app.db import models  # noqa: F401
    from app.seed import seed_database

    if not str(engine.url).startswith("postgresql"):
        Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        result = seed_database(db)
    print(f"Idempotent demo seed completed (ENVIRONMENT={env}): {result}")


if __name__ == "__main__":
    main()
