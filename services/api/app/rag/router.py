from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Chunk, Document, DocumentACL, DocumentVersion
from app.rag.service import chunk_document_text, compute_checksum, scan_content_for_malware

router = APIRouter(tags=["Knowledge & Documents"])

Classification = Literal["public", "internal", "confidential", "restricted"]


class DocumentIngestRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    content_text: str = Field(..., min_length=5, max_length=200000)
    classification: Classification = "internal"
    allowed_roles: list[str] = Field(default_factory=lambda: ["tenant_admin"], min_length=1)
    reason: str = Field(default="Ingested knowledge document", max_length=500)


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    title: str
    object_key: str
    checksum: str
    classification: str
    status: str
    acl_version: int
    version: int
    created_at: datetime
    allowed_roles: list[str] = []
    chunk_count: int = 0


def _doc_response(db: Session, doc: Document) -> DocumentResponse:
    roles = db.execute(
        select(DocumentACL.role_code).where(
            DocumentACL.tenant_id == doc.tenant_id,
            DocumentACL.document_id == doc.id,
        )
    ).scalars().all()
    chunks = db.execute(
        select(Chunk.id).where(Chunk.tenant_id == doc.tenant_id, Chunk.document_id == doc.id)
    ).scalars().all()
    resp = DocumentResponse.model_validate(doc)
    resp.allowed_roles = sorted(roles)
    resp.chunk_count = len(chunks)
    return resp


@router.post("/documents", response_model=DocumentResponse, status_code=201)
def ingest_document(
    body: DocumentIngestRequest,
    principal: Principal = Depends(require_permission("rag:write")),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    checksum = compute_checksum(body.content_text)
    doc = Document(
        tenant_id=principal.tenant_id,
        title=body.title.strip(),
        object_key=f"tenants/{principal.tenant_id}/docs/{uuid.uuid4().hex}.txt",
        checksum=checksum,
        classification=body.classification,
        status="quarantined",
        acl_version=1,
        created_by=principal.user_id,
    )
    db.add(doc)
    db.flush()

    ver = DocumentVersion(
        tenant_id=principal.tenant_id,
        document_id=doc.id,
        version_number=1,
        checksum=checksum,
        content_text=body.content_text,
        scan_status="pending",
    )
    db.add(ver)
    db.flush()

    # Deterministic quarantine malware scan BEFORE chunking or indexing.
    if scan_content_for_malware(body.content_text):
        ver.scan_status = "malware_detected"
        doc.status = "rejected"
        record_audit_and_outbox(
            db,
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="document.rejected_malware",
            event_type="document.rejected",
            resource_type="document",
            resource_id=doc.id,
            aggregate_version=doc.version,
            reason="Quarantine scanner detected malware signature",
            correlation_id=principal.correlation_id,
            after_snapshot={"status": "rejected", "checksum": checksum},
            outbox_payload={"document_id": doc.id, "status": "rejected"},
        )
        db.commit()
        return _doc_response(db, doc)

    ver.scan_status = "clean"
    doc.status = "indexed"

    for role_code in sorted({r.strip() for r in body.allowed_roles if r.strip()}):
        db.add(DocumentACL(tenant_id=principal.tenant_id, document_id=doc.id, role_code=role_code))

    for idx, page_num, text_piece in chunk_document_text(body.content_text):
        db.add(
            Chunk(
                tenant_id=principal.tenant_id,
                document_id=doc.id,
                version_id=ver.id,
                chunk_index=idx,
                page_number=page_num,
                text=text_piece,
                acl_version=doc.acl_version,
                classification=doc.classification,
            )
        )

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="document.indexed",
        event_type="document.indexed",
        resource_type="document",
        resource_id=doc.id,
        aggregate_version=doc.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot={"title": doc.title, "classification": doc.classification, "status": doc.status},
        outbox_payload={"document_id": doc.id, "classification": doc.classification, "acl_version": doc.acl_version},
    )
    db.commit()
    return _doc_response(db, doc)


@router.get("/documents", response_model=list[DocumentResponse])
def list_documents(
    principal: Principal = Depends(require_permission("rag:read")),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    rows = db.execute(
        select(Document).where(Document.tenant_id == principal.tenant_id).order_by(Document.created_at.desc()).limit(100)
    ).scalars().all()
    return [_doc_response(db, d) for d in rows]


@router.post("/documents/{document_id}/revoke", response_model=DocumentResponse)
def revoke_document(
    document_id: str,
    principal: Principal = Depends(require_permission("rag:manage")),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    doc = db.execute(
        select(Document).where(Document.tenant_id == principal.tenant_id, Document.id == document_id)
    ).scalar_one_or_none()
    if doc is None:
        raise ProblemError(status=404, title="Not Found", detail="Document not found.")

    doc.status = "revoked"
    doc.acl_version += 1
    doc.version += 1

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="document.revoked",
        event_type="document.revoked",
        resource_type="document",
        resource_id=doc.id,
        aggregate_version=doc.version,
        reason="Document access revoked and ACL version incremented",
        correlation_id=principal.correlation_id,
        after_snapshot={"status": doc.status, "acl_version": doc.acl_version},
        outbox_payload={"document_id": doc.id, "status": "revoked", "acl_version": doc.acl_version},
    )
    db.commit()
    return _doc_response(db, doc)
