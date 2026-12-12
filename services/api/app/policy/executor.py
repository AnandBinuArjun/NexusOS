"""Deterministic Policy & Tool Executor (AI_AGENTS.md, AI_GOVERNANCE.md).

All AI-generated tool proposals pass through this gate.
- No direct SQL, shell, bash, or arbitrary code execution tools are ever permitted.
- Each agent has an explicit tool allowlist and risk tier mapping.
- R2/R3 actions require an explicit human approval record and cannot run autonomously.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.auth import Principal
from app.core.errors import ProblemError
from app.db.models import ToolCall
from app.policy.tiers import RiskTier, canonical_action_hash

FORBIDDEN_TOOL_FRAGMENTS = ("sql", "shell", "bash", "exec", "eval", "subprocess", "raw_db")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    required_permission: str
    risk_tier: RiskTier
    resource_type: str


TOOL_CATALOG: dict[str, ToolSpec] = {
    "crm.lead.read": ToolSpec("crm.lead.read", "crm:read", RiskTier.R0_READ, "lead"),
    "support.ticket.read": ToolSpec("support.ticket.read", "support:read", RiskTier.R0_READ, "ticket"),
    "knowledge.search": ToolSpec("knowledge.search", "rag:read", RiskTier.R0_READ, "document"),
    "sales.quote.draft": ToolSpec("sales.quote.draft", "sales:write", RiskTier.R1_REVERSIBLE_DRAFT, "quote"),
    "sales.quote.approve": ToolSpec("sales.quote.approve", "approvals:decide", RiskTier.R2_CONSEQUENTIAL, "quote"),
    "finance.payment.disburse": ToolSpec("finance.payment.disburse", "finance:post", RiskTier.R3_HIGH_RISK, "payment"),
    "hr.employee.dismiss": ToolSpec("hr.employee.dismiss", "hr:admin", RiskTier.R3_HIGH_RISK, "employee"),
}

AGENT_ALLOWLISTS: dict[str, frozenset[str]] = {
    "knowledge": frozenset({"knowledge.search"}),
    "support": frozenset({"knowledge.search", "support.ticket.read"}),
    "sales": frozenset({"knowledge.search", "crm.lead.read", "sales.quote.draft"}),
    "finance": frozenset({"knowledge.search"}),
}


def evaluate_and_record_tool_call(
    db: Session,
    *,
    principal: Principal,
    agent_code: str,
    tool_name: str,
    resource_id: str,
    resource_version: int,
    arguments: dict[str, Any],
    reason: str,
    agent_run_id: str | None = None,
) -> ToolCall:
    lower_tool = tool_name.strip().lower()
    action_hash = canonical_action_hash(
        tenant_id=principal.tenant_id,
        tool=tool_name,
        resource_id=resource_id,
        resource_version=resource_version,
        arguments=arguments,
    )

    def _deny(status_code: int, title: str, detail: str, risk: RiskTier = RiskTier.R3_HIGH_RISK, rtype: str = "unknown"):
        rec = ToolCall(
            tenant_id=principal.tenant_id,
            agent_run_id=agent_run_id,
            agent_code=agent_code,
            tool_name=tool_name,
            resource_type=rtype,
            resource_id=resource_id,
            arguments_json=arguments,
            risk_tier=risk.value,
            status="denied",
            reason=detail,
            action_hash=action_hash,
        )
        db.add(rec)
        db.commit()
        raise ProblemError(
            status=status_code,
            title=title,
            detail=detail,
            error_type="https://nexusos.invalid/problems/policy-denied",
        )

    # Unconditional ban on SQL/shell/arbitrary code tools.
    if any(frag in lower_tool for frag in FORBIDDEN_TOOL_FRAGMENTS):
        _deny(403, "Forbidden Tool", f"Tool '{tool_name}' is permanently prohibited (no SQL/shell/code execution).")

    spec = TOOL_CATALOG.get(tool_name)
    if spec is None:
        _deny(403, "Unknown Tool", f"Tool '{tool_name}' is not registered in the deterministic tool catalog.")

    allowlist = AGENT_ALLOWLISTS.get(agent_code, frozenset())
    if tool_name not in allowlist:
        _deny(
            403,
            "Tool Not Allowlisted",
            f"Agent '{agent_code}' is not permitted to invoke '{tool_name}'.",
            risk=spec.risk_tier,
            rtype=spec.resource_type,
        )

    if spec.required_permission not in principal.permissions:
        _deny(
            403,
            "Permission Denied",
            f"Delegated user lacks required permission '{spec.required_permission}'.",
            risk=spec.risk_tier,
            rtype=spec.resource_type,
        )

    # R2 and R3 actions NEVER execute autonomously through the AI gateway.
    if spec.risk_tier in {RiskTier.R2_CONSEQUENTIAL, RiskTier.R3_HIGH_RISK}:
        rec = ToolCall(
            tenant_id=principal.tenant_id,
            agent_run_id=agent_run_id,
            agent_code=agent_code,
            tool_name=tool_name,
            resource_type=spec.resource_type,
            resource_id=resource_id,
            arguments_json=arguments,
            risk_tier=spec.risk_tier.value,
            status="waiting_approval",
            reason=f"Requires explicit human approval ({spec.risk_tier.value}).",
            action_hash=action_hash,
        )
        db.add(rec)
        db.commit()
        raise ProblemError(
            status=409,
            title="Approval Required",
            detail=f"Tool '{tool_name}' ({spec.risk_tier.value}) cannot execute autonomously without bound human approval.",
            error_type="https://nexusos.invalid/problems/approval-required",
        )

    rec = ToolCall(
        tenant_id=principal.tenant_id,
        agent_run_id=agent_run_id,
        agent_code=agent_code,
        tool_name=tool_name,
        resource_type=spec.resource_type,
        resource_id=resource_id,
        arguments_json=arguments,
        risk_tier=spec.risk_tier.value,
        status="allowed",
        reason=reason,
        action_hash=action_hash,
    )
    db.add(rec)
    db.commit()
    return rec
