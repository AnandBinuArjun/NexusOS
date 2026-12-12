# Architecture
Start modular monolith; split services only after measured scaling or isolation needs. Next.js UI -> API gateway -> FastAPI domain modules -> PostgreSQL. Temporal workers execute durable workflows; transactional outbox publishes domain events; Redis handles cache/rate limits, never authoritative financial state. Object storage holds versioned documents; pgvector holds permission-filtered embeddings. Separate AI gateway and tool executor. OIDC identity, tenant context derived from verified membership. OpenTelemetry traces across requests, workflows and model calls.
```mermaid
flowchart TD
 U[Web mobile voice email chat] --> G[API gateway and identity]
 G --> D[Domain services]
 G --> A[AI gateway and RAG]
 A --> P[Policy and tool executor]
 P --> D
 D --> DB[(PostgreSQL)]
 D --> O[Transactional outbox]
 O --> W[Temporal workflows]
 W --> P
 A --> V[(Vector index)]
 D --> S[(Object storage)]
 D --> M[Telemetry and audit]
 A --> M
 W --> M
```
AWS mapping: Connect/Lex for voice, Lambda for adapters, Bedrock for inference, S3 for documents, OpenSearch Serverless optional at scale, CloudWatch for logs/alarms, Athena/Glue/QuickSight for analytics, KMS for encryption. SageMaker optional for offline evaluation. Avoid duplicating PostgreSQL and DynamoDB unless a demonstrated access pattern warrants it. Local stack uses Docker Compose and mock integrations.
