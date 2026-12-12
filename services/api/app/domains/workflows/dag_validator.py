"""Deterministic DAG validator for NexusOS Automation Studio workflow graphs."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Literal

NodeType = Literal[
    "trigger",
    "condition",
    "crm_action",
    "erp_action",
    "ai_task",
    "approval",
    "delay",
    "notification",
    "error_handler",
]


@dataclass(frozen=True)
class WorkflowNode:
    id: str
    node_type: NodeType
    label: str
    risk_tier: Literal["R0", "R1", "R2", "R3"] = "R0"


@dataclass(frozen=True)
class WorkflowEdge:
    source: str
    target: str


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    execution_order: list[str] = field(default_factory=list)


def validate_workflow_dag(nodes: list[WorkflowNode], edges: list[WorkflowEdge]) -> ValidationResult:
    errors: list[str] = []
    if not nodes:
        return ValidationResult(valid=False, errors=["Workflow must contain at least one node."])

    node_map: dict[str, WorkflowNode] = {}
    for n in nodes:
        if n.id in node_map:
            errors.append(f"Duplicate node id '{n.id}'.")
        node_map[n.id] = n

    triggers = [n for n in nodes if n.node_type == "trigger"]
    if len(triggers) != 1:
        errors.append(f"Workflow must have exactly 1 trigger node (found {len(triggers)}).")

    adj: dict[str, list[str]] = {n.id: [] for n in nodes}
    indegree: dict[str, int] = {n.id: 0 for n in nodes}
    for e in edges:
        if e.source not in node_map or e.target not in node_map:
            errors.append(f"Dangling edge {e.source} -> {e.target}: node not found.")
            continue
        adj[e.source].append(e.target)
        indegree[e.target] += 1

    # Require an approval node anywhere upstream if any R2/R3 node exists.
    has_high_risk = any(n.risk_tier in {"R2", "R3"} for n in nodes if n.node_type != "approval")
    has_approval = any(n.node_type == "approval" for n in nodes)
    if has_high_risk and not has_approval:
        errors.append("Workflow contains R2/R3 action node(s) without a required human approval node.")

    # Cycle detection via Kahn's topological sort.
    q = deque([nid for nid, deg in indegree.items() if deg == 0])
    order: list[str] = []
    while q:
        cur = q.popleft()
        order.append(cur)
        for nxt in adj[cur]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                q.append(nxt)

    if len(order) != len(node_map):
        errors.append("Workflow graph contains a cycle and cannot be published as a DAG.")

    return ValidationResult(valid=len(errors) == 0, errors=errors, execution_order=order if not errors else [])
