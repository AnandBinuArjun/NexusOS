# Known Limitations

1. **No software licence assigned yet:** Repository owner must choose and add a `LICENSE` file.
2. **Local AI & RAG adapters:** Default RAG retrieval uses deterministic lexical scoring (`local-extractive-grounded-v1`). External LLMs (Bedrock, OpenAI-compatible, Anthropic-compatible, Ollama) and live `pgvector` embeddings require credentials and evaluation against a curated holdout set.
3. **Binary document parsing:** PDF (`pypdf`) and DOCX (`python-docx`) return explicit `ValueError` until optional dependencies are installed; `txt`, `md`, `csv`, and `html` work natively.
4. **Malware scanning:** Local quarantine checks EICAR/PE signatures; production requires ClamAV or a sandboxed scanning service.
5. **Temporal worker:** `services/worker/workflows.py` defines durable contracts; a live Temporal worker process and React Flow visual builder are not yet wired.
6. **External integrations:** Email, WhatsApp, and Amazon Connect/Lex remain `mode='mock'`. No live sends or payments execute.
7. **Compliance & certification:** Controls support readiness only — no claim of ISO 27001, SOC 2, GDPR, DPDP, tax, VAT, GST, MTD, or payroll certification.
8. **Screenshots:** Not yet captured in-repo because Playwright browser binaries are absent in the current sandbox (see [docs/SCREENSHOTS.md](SCREENSHOTS.md)).
