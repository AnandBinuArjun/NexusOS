#!/usr/bin/env bash
set -euo pipefail

echo "1. Installing Python dependencies..."
python -m pip install -r services/api/requirements.txt -r services/api/requirements-dev.txt

echo "2. Validating ordered SQL migrations (dry-run)..."
python scripts/apply_migrations.py --dry-run

echo "3. Seeding synthetic demo tenants (local mode)..."
ENVIRONMENT=local python scripts/seed_demo.py

echo "4. Verifying OpenAPI contract and docs links..."
python scripts/check_openapi_paths.py
python scripts/validate_docs.py

echo "Bootstrap complete."
