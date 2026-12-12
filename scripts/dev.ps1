# Windows PowerShell helper matching Makefile commands (ADR-0007).
param(
    [Parameter(Position=0)]
    [ValidateSet("bootstrap", "test", "lint", "seed", "openapi", "api", "web")]
    [string]$Task = "test"
)

$ErrorActionPreference = "Stop"

switch ($Task) {
    "bootstrap" {
        python -m pip install -r services/api/requirements.txt -r services/api/requirements-dev.txt
        Push-Location apps/web
        npm.cmd install
        Pop-Location
    }
    "test" {
        $env:PYTHONPATH = "services/api"
        python -m pytest tests/unit tests/integration tests/security -m "not postgres" -v
    }
    "lint" {
        python -m ruff check services/api tests scripts
        Push-Location apps/web
        npm.cmd run lint
        npm.cmd run typecheck
        Pop-Location
    }
    "seed" {
        $env:PYTHONPATH = "services/api"
        python -m app.seed
    }
    "openapi" {
        $env:PYTHONPATH = "services/api"
        python scripts/export_openapi.py
    }
    "api" {
        $env:PYTHONPATH = "services/api"
        $env:ENVIRONMENT = "local"
        $env:ALLOW_LOCAL_DEV_AUTH = "true"
        python -m uvicorn app.main:app --reload --port 8000
    }
    "web" {
        Push-Location apps/web
        npm.cmd run dev
        Pop-Location
    }
}
