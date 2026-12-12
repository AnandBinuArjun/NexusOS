# Quick Start Guide

> Synthetic demo data only. **Never use local defaults in staging or production.**

## Prerequisites
- **Python:** 3.12+
- **Node.js:** 22+ (with `npm`)
- **Optional (for full PostgreSQL `pgvector` + Redis + MinIO + Temporal stack):** Docker Desktop / Docker Engine with Compose v2

## 1. Clone & Environment Setup
```bash
git clone https://github.com/AnandBinuArjun/NexusOS.git
cd NexusOS
cp .env.example .env
```

## 2. Windows PowerShell (Zero-Docker Local Mode)
```powershell
# Install dependencies (use npm.cmd if PowerShell blocks npm.ps1)
.\scripts\dev.ps1 bootstrap

# Seed two isolated synthetic demo tenants (acme-demo & globex-demo)
.\scripts\dev.ps1 seed

# Start FastAPI backend on http://localhost:8000
.\scripts\dev.ps1 api

# In a second terminal, start Next.js frontend on http://localhost:3000
.\scripts\dev.ps1 web
```

## 3. Linux / macOS
```bash
make bootstrap
make seed
python -m uvicorn app.main:app --app-dir services/api --reload --port 8000
cd apps/web && npm run dev
```

## 4. Docker Compose (PostgreSQL 16 + `pgvector`, Redis, MinIO, API, Web)
```bash
docker compose up --build
# Optional Temporal workflow server (Phase 2 profile)
docker compose --profile phase2 up --build
```

Apply SQL migrations in order (`0001`–`0007`) against PostgreSQL using `nexusos_migrator` (see `.github/workflows/ci.yml`).

## 5. Health Checks & Tests
```bash
curl http://localhost:8000/healthz
curl http://localhost:8000/readyz
python scripts/check_openapi_paths.py
python -m pytest tests/unit tests/integration tests/security tests/ai_eval -m "not postgres" -v
```

## 6. Resetting Local State
Remove `nexusos_local_dev.db` (SQLite) or run `docker compose down -v` (Docker volumes).
