# Contributing to NexusOS

> Designed and developed by **Anand Binu Arjun (ABARJUN.ONLINE)**

Thank you for contributing to NexusOS. Please follow the mandatory rules in [AGENTS.md](AGENTS.md).

## Workflow
1. Fork or branch from `main` using a descriptive branch name (e.g., `feat/...`, `fix/...`, `docs/...`).
2. Keep changes focused on one vertical slice (migration, API contract, UI, tests, docs).
3. Never commit secrets, `.env` files, local SQLite `*.db` files, or production customer data.
4. Run verification before opening a pull request:
   ```bash
   python scripts/check_openapi_paths.py
   python scripts/validate_docs.py
   python -m pytest tests/unit tests/integration tests/security tests/ai_eval -m "not postgres" -v
   ```
5. Update `packages/contracts/openapi.json` whenever API routes change (`python scripts/export_openapi.py`).
6. Describe actual commands run, test results, and any remaining limitations honestly in your PR.

## Contact
Questions: [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU) · [ABARJUN.ONLINE](https://abarjun.online)
