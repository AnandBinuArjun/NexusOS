"""Generate docs/API_REFERENCE.md directly from packages/contracts/openapi.json."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    spec = json.loads((ROOT / "packages" / "contracts" / "openapi.json").read_text(encoding="utf-8"))
    by_tag: dict[str, list[tuple[str, str, str]]] = defaultdict(list)

    total_ops = 0
    for path, methods in sorted(spec.get("paths", {}).items()):
        for method, meta in sorted(methods.items()):
            tags = meta.get("tags") or ["General"]
            summary = meta.get("summary") or meta.get("description") or ""
            summary = summary.strip().splitlines()[0] if summary else ""
            by_tag[tags[0]].append((method.upper(), path, summary))
            total_ops += 1

    lines = [
        "# NexusOS API Reference",
        "",
        "> Auto-generated from [`packages/contracts/openapi.json`](../packages/contracts/openapi.json) using `scripts/generate_api_reference.py`. **Never edit manually.**",
        "",
        f"- **Base URL (local):** `http://localhost:8000`",
        f"- **Total Operations:** `{total_ops}`",
        "- **Error Format:** RFC 9457 (`application/problem+json`) with `correlation_id`",
        "- **Auth:** `HttpOnly` cookie (`nexusos_session`) + `X-CSRF-Token` on mutations, **or** `Authorization: Bearer <token>`",
        "- **Concurrency & Idempotency:** `Idempotency-Key` on create actions; `If-Match: \"<version>\"` on updates",
        "",
        "## Example Request (cURL)",
        "```bash",
        "curl -s http://localhost:8000/api/v1/auth/me \\",
        "  -H \"Authorization: Bearer <TOKEN>\" \\",
        "  -H \"X-Tenant-Id: acme-demo\"",
        "```",
        "",
    ]

    for tag in sorted(by_tag):
        lines.append(f"## {tag}")
        lines.append("")
        lines.append("| Method | Path | Summary |")
        lines.append("|---|---|---|")
        for method, path, summary in by_tag[tag]:
            lines.append(f"| `{method}` | `{path}` | {summary} |")
        lines.append("")

    out = ROOT / "docs" / "API_REFERENCE.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {out} ({total_ops} operations across {len(by_tag)} groups).")


if __name__ == "__main__":
    main()
