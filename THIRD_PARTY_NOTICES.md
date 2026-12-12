# Third-Party Notices

NexusOS uses open-source dependencies declared in:
- [services/api/requirements.txt](services/api/requirements.txt) & [services/api/requirements-dev.txt](services/api/requirements-dev.txt) (Python / FastAPI / SQLAlchemy / Pydantic / PyJWT / cryptography / psycopg / pytest / ruff / pip-audit)
- [apps/web/package.json](apps/web/package.json) (Next.js / React / TypeScript / Lucide React / ESLint)
- [compose.yaml](compose.yaml) (PostgreSQL + `pgvector`, Redis, MinIO, Temporal)

All third-party packages remain under their respective upstream licences. Run `pip-audit` and `npm audit` for dependency advisories.
