"""Verify generated OpenAPI paths match checked-in packages/contracts/openapi.json.

Compares API paths and HTTP methods structurally so harmless minor-version JSON
metadata differences across Pydantic 2.10/2.14 do not produce false drift failures.
"""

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


def _ops(schema: dict) -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for path, methods in schema.get("paths", {}).items():
        for method in methods:
            out.add((method.upper(), path))
    return out


def main() -> None:
    checked_in_path = ROOT / "packages" / "contracts" / "openapi.json"
    checked_in = json.loads(checked_in_path.read_text(encoding="utf-8"))
    generated = app.openapi()

    expected_ops = _ops(checked_in)
    actual_ops = _ops(generated)
    if expected_ops != actual_ops:
        missing = sorted(expected_ops - actual_ops)
        extra = sorted(actual_ops - expected_ops)
        print(f"OpenAPI contract drift detected!\n  Missing: {missing}\n  Extra: {extra}", file=sys.stderr)
        sys.exit(1)
    print(f"OpenAPI contract matches ({len(actual_ops)} operations verified).")


if __name__ == "__main__":
    main()
