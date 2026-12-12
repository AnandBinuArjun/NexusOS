# Repository scaffold
```text
apps/web/
services/api/app/domains/{identity,crm,sales,finance,support,inventory,procurement,hr,projects}/
services/api/app/{policy,integrations,rag,ai,audit}/
services/worker/
packages/contracts/
packages/ui/
infra/{compose,terraform}/
migrations/
tests/{unit,integration,e2e,security,ai_eval}/
docs/{adr,runbooks}/
.github/workflows/
```
Root: README.md, AGENTS.md, .env.example, compose.yaml, Makefile, lockfiles. Commands: make bootstrap, make dev, make migrate, make seed, make test, make lint, make security, make eval. Implement and document actual commands; do not claim they exist until created.
