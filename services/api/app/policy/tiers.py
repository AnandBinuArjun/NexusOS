"""Deterministic risk tier & approval contract definitions (AI_GOVERNANCE.md).

Phase 0 defines typed enums and hashing helpers only. Tool execution and approval
workflows are implemented in Phase 2 and Phase 3.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import Any


class RiskTier(StrEnum):
    R0_READ = "R0"
    R1_REVERSIBLE_DRAFT = "R1"
    R2_CONSEQUENTIAL = "R2"
    R3_HIGH_RISK = "R3"


def canonical_action_hash(
    *,
    tenant_id: str,
    tool: str,
    resource_id: str,
    resource_version: int,
    arguments: dict[str, Any],
) -> str:
    payload = {
        "tenant_id": tenant_id,
        "tool": tool,
        "resource_id": resource_id,
        "resource_version": resource_version,
        "arguments": arguments,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
