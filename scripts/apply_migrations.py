"""Ordered, checksum-tracked PostgreSQL SQL migration runner.

Uses MIGRATION_DATABASE_URL (schema-owner role), NEVER the runtime app role.
Tracks applied migrations and SHA-256 checksums in `schema_migrations`, prevents
duplicate application, and fails loudly if a historical migration was modified.

Usage:
    python scripts/apply_migrations.py --dry-run
    python scripts/apply_migrations.py
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = ROOT / "migrations" / "sql"


def discover_migrations() -> list[tuple[str, str, str]]:
    """Return sorted list of (filename, sha256_checksum, sql_content)."""
    if not MIGRATIONS_DIR.exists():
        raise FileNotFoundError(f"Migrations directory not found: {MIGRATIONS_DIR}")
    items: list[tuple[str, str, str]] = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        content = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        items.append((path.name, checksum, content))
    return items


def apply_migrations(*, dry_run: bool = False) -> None:
    migrations = discover_migrations()
    if not migrations:
        print("No SQL migrations found.")
        return

    if dry_run:
        print(f"Discovered {len(migrations)} ordered SQL migration(s):")
        for name, checksum, _ in migrations:
            print(f"  - {name}  (sha256:{checksum[:12]})")
        return

    db_url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not db_url:
        print("ERROR: MIGRATION_DATABASE_URL must be set to the schema-owner role URL.", file=sys.stderr)
        sys.exit(1)
    if not db_url.startswith("postgresql"):
        print("ERROR: apply_migrations.py targets PostgreSQL only (never SQLite).", file=sys.stderr)
        sys.exit(1)

    engine = create_engine(db_url, future=True)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    filename varchar(255) PRIMARY KEY,
                    checksum char(64) NOT NULL,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
        )
        applied_rows = conn.execute(text("SELECT filename, checksum FROM schema_migrations")).all()
        applied = {str(row[0]): str(row[1]) for row in applied_rows}

    newly_applied = 0
    for name, checksum, sql_content in migrations:
        if name in applied:
            if applied[name] != checksum:
                print(
                    f"ERROR: Historical migration '{name}' checksum mismatch! "
                    f"Recorded={applied[name][:12]} Current={checksum[:12]}",
                    file=sys.stderr,
                )
                sys.exit(1)
            print(f"SKIP (already applied): {name}")
            continue

        print(f"APPLY: {name} (sha256:{checksum[:12]})")
        with engine.begin() as conn:
            conn.exec_driver_sql(sql_content)
            conn.execute(
                text("INSERT INTO schema_migrations (filename, checksum) VALUES (:f, :c)"),
                {"f": name, "c": checksum},
            )
        newly_applied += 1

    print(f"Migrations complete: {newly_applied} applied, {len(migrations) - newly_applied} skipped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply numbered NexusOS SQL migrations.")
    parser.add_argument("--dry-run", action="store_true", help="List discovered migrations and checksums without connecting.")
    args = parser.parse_args()
    apply_migrations(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
