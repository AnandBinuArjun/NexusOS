"""Ordered, checksum-tracked PostgreSQL SQL migration runner.

Uses MIGRATION_DATABASE_URL (schema-owner role), NEVER the runtime app role.
Executes trusted SQL migration files directly through psycopg (with zero client-side
`%` placeholder interpolation so PostgreSQL `format('%I', ...)` works natively) and
in `autocommit=True` mode so files containing `BEGIN; ... COMMIT;` execute cleanly.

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

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = ROOT / "migrations" / "sql"


def normalize_psycopg_dsn(db_url: str) -> str:
    """Convert SQLAlchemy URL (postgresql+psycopg://...) into a native psycopg DSN."""
    url = db_url.strip()
    if url.startswith("postgresql+psycopg://"):
        return "postgresql://" + url[len("postgresql+psycopg://") :]
    if url.startswith("postgresql+psycopg2://"):
        return "postgresql://" + url[len("postgresql+psycopg2://") :]
    return url


def discover_migrations(migrations_dir: Path = MIGRATIONS_DIR) -> list[tuple[str, str, str]]:
    """Return sorted list of (filename, sha256_checksum, sql_content)."""
    if not migrations_dir.exists():
        raise FileNotFoundError(f"Migrations directory not found: {migrations_dir}")
    items: list[tuple[str, str, str]] = []
    for path in sorted(migrations_dir.glob("*.sql")):
        content = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        items.append((path.name, checksum, content))
    return items


def verify_checksum(name: str, expected_checksum: str, actual_checksum: str) -> None:
    if expected_checksum != actual_checksum:
        raise ValueError(
            f"Historical migration '{name}' checksum mismatch! "
            f"Recorded={expected_checksum[:12]} Current={actual_checksum[:12]}"
        )


def apply_migrations(*, dry_run: bool = False, migrations_dir: Path = MIGRATIONS_DIR) -> None:
    migrations = discover_migrations(migrations_dir)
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

    import psycopg  # type: ignore[import-not-found]

    dsn = normalize_psycopg_dsn(db_url)
    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    filename varchar(255) PRIMARY KEY,
                    checksum char(64) NOT NULL,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            cur.execute("SELECT filename, checksum FROM schema_migrations")
            applied = {str(row[0]): str(row[1]) for row in cur.fetchall()}

            newly_applied = 0
            for name, checksum, sql_content in migrations:
                if name in applied:
                    try:
                        verify_checksum(name, applied[name], checksum)
                    except ValueError as exc:
                        print(f"ERROR: {exc}", file=sys.stderr)
                        sys.exit(1)
                    print(f"SKIP (already applied): {name}")
                    continue

                print(f"APPLY: {name} (sha256:{checksum[:12]})")
                # Passing no params executes raw SQL directly in psycopg3 without `%` interpolation,
                # preserving PostgreSQL `format('%I', ...)` and migration-managed BEGIN/COMMIT blocks.
                cur.execute(sql_content.encode("utf-8"))
                # Recorded ONLY after migration SQL succeeds without raising.
                cur.execute(
                    "INSERT INTO schema_migrations (filename, checksum) VALUES (%s, %s)",
                    (name, checksum),
                )
                newly_applied += 1

    print(f"Migrations complete: {newly_applied} applied, {len(migrations) - newly_applied} skipped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply numbered NexusOS SQL migrations.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List discovered migrations and checksums without connecting.",
    )
    args = parser.parse_args()
    apply_migrations(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
