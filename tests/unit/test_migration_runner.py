"""Unit tests for scripts/apply_migrations.py URL normalization, ordering & checksum validation."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "apply_migrations.py"
spec = importlib.util.spec_from_file_location("apply_migrations", SCRIPT_PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_normalize_psycopg_dsn():
    assert mod.normalize_psycopg_dsn("postgresql+psycopg://u:p@db:5432/n") == "postgresql://u:p@db:5432/n"
    assert mod.normalize_psycopg_dsn("postgresql://u:p@db:5432/n") == "postgresql://u:p@db:5432/n"


def test_discover_migrations_ordered_and_contains_format_i():
    items = mod.discover_migrations()
    names = [n for n, _, _ in items]
    assert names == sorted(names)
    assert len(names) >= 8
    assert "0001_phase0_phase1_schema_rls.sql" in names
    assert "%I" in items[0][2]


def test_verify_checksum_rejects_tampering():
    mod.verify_checksum("0001.sql", "abc123", "abc123")
    with pytest.raises(ValueError, match="checksum mismatch"):
        mod.verify_checksum("0001.sql", "abc123", "tampered")
