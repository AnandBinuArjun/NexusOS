# NexusOS local bootstrap script (Windows PowerShell).
$ErrorActionPreference = "Stop"

Write-Host "1. Installing Python dev dependencies..."
python -m pip install -r services/api/requirements.txt -r services/api/requirements-dev.txt

Write-Host "2. Validating ordered SQL migrations (dry-run)..."
python scripts/apply_migrations.py --dry-run

Write-Host "3. Seeding synthetic demo tenants (local SQLite mode)..."
$env:ENVIRONMENT = "local"
python scripts/seed_demo.py

Write-Host "4. Verifying OpenAPI contract and docs links..."
python scripts/check_openapi_paths.py
python scripts/validate_docs.py

Write-Host "Bootstrap complete. Start API with '.\scripts\dev.ps1 api' and Web with '.\scripts\dev.ps1 web'."
