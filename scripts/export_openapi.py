"""Export FastAPI OpenAPI schema to packages/contracts/openapi.json."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_LOCAL_DEV_AUTH", "true")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.main import app  # noqa: E402


def main() -> None:
    out_path = ROOT / "packages" / "contracts" / "openapi.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    schema = app.openapi()
    out_path.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Exported OpenAPI contract to {out_path}")


if __name__ == "__main__":
    main()
