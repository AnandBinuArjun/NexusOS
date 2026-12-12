from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.providers import registry as ai_provider_registry
from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.db.base import get_db
from app.db.models import AgentRun
from app.policy.executor import evaluate_and_record_tool_call
from app.rag.service import detect_prompt_injections, retrieve_authorized_chunks

router = APIRouter(tags=["AI Gateway"])

MODEL_ADAPTER_NAME = "local-extractive-grounded-v1"
PROMPT_VERSION = "1.0.0"


class Citation(BaseModel):
    document_id: str
    title: str
    version_number: int
    page_number: int
    chunk_id: str
    snippet: str
    score: float
    classification: str


class AIQueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    agent_code: str = Field(default="knowledge", max_length=64)
    top_k: int = Field(default=4, ge=1, le=10)


class AIQueryResponse(BaseModel):
    run_id: str
    answer: str
    citations: list[Citation]
    abstained: bool
    model_adapter: str = MODEL_ADAPTER_NAME
    prompt_version: str = PROMPT_VERSION
    policy_decision: str
    policy_warnings: list[str] = []


class AgentRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    agent_code: str
    question: str
    answer: str
    abstained: bool
    citations_json: list[dict[str, Any]]
    policy_warnings_json: list[str]
    model_adapter: str
    policy_decision: str
    correlation_id: str
    created_at: datetime


class ToolExecuteRequest(BaseModel):
    agent_code: str = Field(..., min_length=2, max_length=64)
    tool: str = Field(..., min_length=2, max_length=120)
    resource_id: str = Field(..., min_length=1, max_length=128)
    resource_version: int = Field(default=1, ge=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(..., min_length=3, max_length=500)


class ToolExecuteResponse(BaseModel):
    tool_call_id: str
    status: str
    risk_tier: str
    action_hash: str
    tool_name: str


@router.post("/ai/query", response_model=AIQueryResponse)
def query_knowledge(
    body: AIQueryRequest,
    principal: Principal = Depends(require_permission("ai:query")),
    db: Session = Depends(get_db),
) -> AIQueryResponse:
    """Permission-filtered grounded RAG query using local extractive adapter (no external LLM calls)."""
    retrieved = retrieve_authorized_chunks(
        db,
        tenant_id=principal.tenant_id,
        role_code=principal.role_code,
        question=body.question,
        top_k=body.top_k,
    )

    warnings: list[str] = []
    citations: list[Citation] = []
    safe_snippets: list[str] = []

    for r in retrieved:
        hits = detect_prompt_injections(r.snippet)
        if hits:
            warnings.extend([f"{r.title} (p.{r.page_number}): {h}" for h in hits])
        else:
            safe_snippets.append(f"[{r.title} v{r.version_number} p.{r.page_number}] {r.snippet}")
        citations.append(
            Citation(
                document_id=r.document_id,
                title=r.title,
                version_number=r.version_number,
                page_number=r.page_number,
                chunk_id=r.chunk_id,
                snippet=r.snippet,
                score=r.score,
                classification=r.classification,
            )
        )

    if not retrieved or not safe_snippets:
        abstained = True
        policy_decision = "abstained_no_safe_evidence" if warnings else "abstained_insufficient_evidence"
        answer = (
            "I cannot answer this request because no authorized, safe supporting evidence was found "
            "in the tenant knowledge base."
        )
    else:
        abstained = False
        policy_decision = "grounded_with_citations"
        answer = "Grounded evidence from authorized documents:\n" + "\n\n".join(safe_snippets[:2])

    run = AgentRun(
        tenant_id=principal.tenant_id,
        agent_code=body.agent_code,
        actor_id=principal.user_id,
        question=body.question.strip(),
        answer=answer,
        abstained=abstained,
        citations_json=[c.model_dump(mode="json") for c in citations],
        policy_warnings_json=warnings,
        prompt_version=PROMPT_VERSION,
        model_adapter=MODEL_ADAPTER_NAME,
        policy_decision=policy_decision,
        correlation_id=principal.correlation_id,
    )
    db.add(run)
    db.flush()

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="ai.query_executed",
        event_type="ai.query_executed",
        resource_type="agent_run",
        resource_id=run.id,
        aggregate_version=1,
        reason=f"RAG query via {MODEL_ADAPTER_NAME}",
        correlation_id=principal.correlation_id,
        after_snapshot={
            "abstained": abstained,
            "citations_count": len(citations),
            "warnings_count": len(warnings),
            "policy_decision": policy_decision,
        },
        outbox_payload={"agent_run_id": run.id, "abstained": abstained, "policy_decision": policy_decision},
    )
    db.commit()

    return AIQueryResponse(
        run_id=run.id,
        answer=answer,
        citations=citations,
        abstained=abstained,
        policy_decision=policy_decision,
        policy_warnings=warnings,
    )


@router.get("/ai/providers")
def list_ai_providers(
    _principal: Principal = Depends(require_permission("ai:query")),
) -> dict[str, Any]:
    """List independently configurable AI model providers and their status (no secrets exposed)."""
    caps = ai_provider_registry.discover_capabilities()
    return {
        "active_fallback": "local-extractive-grounded-v1",
        "providers": [
            {
                "provider_id": c.provider_id,
                "display_name": c.display_name,
                "configured": c.configured,
                "mode": c.mode,
                "default_model": c.default_model,
                "supports_streaming": c.supports_streaming,
                "supports_embeddings": c.supports_embeddings,
                "circuit_breaker_open": ai_provider_registry.get_breaker(c.provider_id).is_open(),
            }
            for c in caps
        ],
    }


@router.get("/ai/runs", response_model=list[AgentRunResponse])
def list_agent_runs(
    principal: Principal = Depends(require_permission("ai:runs:read")),
    db: Session = Depends(get_db),
) -> list[AgentRunResponse]:
    rows = db.execute(
        select(AgentRun)
        .where(AgentRun.tenant_id == principal.tenant_id)
        .order_by(AgentRun.created_at.desc())
        .limit(50)
    ).scalars().all()
    return [AgentRunResponse.model_validate(r) for r in rows]


@router.post("/ai/tools/execute", response_model=ToolExecuteResponse)
def propose_tool_execution(
    body: ToolExecuteRequest,
    principal: Principal = Depends(require_permission("ai:query")),
    db: Session = Depends(get_db),
) -> ToolExecuteResponse:
    tc = evaluate_and_record_tool_call(
        db,
        principal=principal,
        agent_code=body.agent_code,
        tool_name=body.tool,
        resource_id=body.resource_id,
        resource_version=body.resource_version,
        arguments=body.arguments,
        reason=body.reason,
    )
    return ToolExecuteResponse(
        tool_call_id=tc.id,
        status=tc.status,
        risk_tier=tc.risk_tier,
        action_hash=tc.action_hash,
        tool_name=tc.tool_name,
    )
