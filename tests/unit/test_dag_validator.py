"""Unit tests for deterministic workflow DAG validation."""

from __future__ import annotations

from app.domains.workflows.dag_validator import WorkflowEdge, WorkflowNode, validate_workflow_dag


def test_valid_dag_with_approval_passes():
    nodes = [
        WorkflowNode("t1", "trigger", "Lead Created"),
        WorkflowNode("a1", "approval", "Finance Approval", "R2"),
        WorkflowNode("e1", "erp_action", "Create Order", "R2"),
    ]
    edges = [WorkflowEdge("t1", "a1"), WorkflowEdge("a1", "e1")]
    res = validate_workflow_dag(nodes, edges)
    assert res.valid is True
    assert res.execution_order == ["t1", "a1", "e1"]


def test_cycle_is_rejected():
    nodes = [
        WorkflowNode("t1", "trigger", "Start"),
        WorkflowNode("n1", "condition", "Check A"),
        WorkflowNode("n2", "crm_action", "Update Lead"),
    ]
    edges = [WorkflowEdge("t1", "n1"), WorkflowEdge("n1", "n2"), WorkflowEdge("n2", "n1")]
    res = validate_workflow_dag(nodes, edges)
    assert res.valid is False
    assert any("cycle" in e.lower() for e in res.errors)


def test_high_risk_action_without_approval_is_rejected():
    nodes = [
        WorkflowNode("t1", "trigger", "Start"),
        WorkflowNode("e1", "erp_action", "Post Payment", "R3"),
    ]
    edges = [WorkflowEdge("t1", "e1")]
    res = validate_workflow_dag(nodes, edges)
    assert res.valid is False
    assert any("approval" in e.lower() for e in res.errors)


def test_missing_trigger_and_dangling_edge_rejected():
    nodes = [WorkflowNode("n1", "crm_action", "Update")]
    edges = [WorkflowEdge("n1", "missing")]
    res = validate_workflow_dag(nodes, edges)
    assert res.valid is False
    assert any("trigger" in e.lower() for e in res.errors)
    assert any("dangling" in e.lower() for e in res.errors)
