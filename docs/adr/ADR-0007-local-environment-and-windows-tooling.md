# ADR-0007: Windows Developer Tooling and Local Verification Strategy

- **Status:** Accepted
- **Date:** 2026-12-12
- **Context:** The local workstation runs Windows PowerShell 5.1 with Node.js `v26.13.0`, `npm.cmd` `11.20.0`, and Python `3.12.10`. `docker`, `psql`, `pnpm`, `uv`, and `make` are not installed on PATH. `REPOSITORY_STRUCTURE.md` references `Makefile` commands.
- **Decision:**
  1. Provide both a standard POSIX `Makefile` (for Linux/macOS/CI) and a Windows PowerShell companion script `scripts/dev.ps1`.
  2. Use `npm` (`package-lock.json`) for `apps/web/` since `npm.cmd` is available and `pnpm` is not installed locally.
  3. Use `pip` with pinned dependencies in `services/api/requirements.txt` and `services/api/requirements-dev.txt`.
  4. Dual-engine SQLAlchemy ORM compatibility (PostgreSQL `psycopg` in production/Docker/CI + SQLite in local zero-dependency tests) while keeping **real PostgreSQL DDL/RLS migrations** as the authoritative schema and flagging SQLite tests explicitly as *not* verifying PostgreSQL RLS or `numeric` DB-level constraints.
  5. Record the missing local Docker/PostgreSQL daemon as an explicit residual verification risk to be cleared in CI or once Docker Desktop is installed.
- **Consequences:** Immediate real testing and UI builds on the current workstation without fabricating PostgreSQL RLS test results.
