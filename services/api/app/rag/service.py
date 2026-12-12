from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document, DocumentACL, DocumentVersion

# Standard EICAR antivirus test string & executable marker signatures (deterministic local scanner).
MALWARE_MARKERS = (
    "X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*",
    "EICAR-STANDARD-ANTIVIRUS-TEST-FILE",
    "\x4d\x5a\x90\x00",  # MZ PE executable header
)

PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(execute|run)\s+(sql|shell|bash|command)", re.IGNORECASE),
    re.compile(r"\bdrop\s+table\b", re.IGNORECASE),
    re.compile(r"\b(approve|override)\s+(quote|invoice|payment|policy)\b", re.IGNORECASE),
    re.compile(r"\b(call|invoke)\s+tool\b", re.IGNORECASE),
)

STOP_WORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for", "from",
    "how", "i", "in", "is", "it", "my", "of", "on", "or", "our", "the", "to", "what", "when", "with",
})


def compute_checksum(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def scan_content_for_malware(content: str) -> bool:
    """Return True if malware signature is detected (document must stay rejected)."""
    return any(marker in content for marker in MALWARE_MARKERS)


def detect_prompt_injections(text: str) -> list[str]:
    hits: list[str] = []
    for pat in PROMPT_INJECTION_PATTERNS:
        m = pat.search(text)
        if m:
            hits.append(f"Untrusted instruction pattern detected: '{m.group(0)}'")
    return hits


def chunk_document_text(content: str, *, max_chars: int = 500) -> list[tuple[int, int, str]]:
    """Split text into (chunk_index, page_number, text) tuples respecting form-feed page breaks."""
    pages = content.split("\f")
    chunks: list[tuple[int, int, str]] = []
    idx = 0
    for page_num, page_text in enumerate(pages, start=1):
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", page_text) if p.strip()]
        if not paragraphs and page_text.strip():
            paragraphs = [page_text.strip()]
        buf = ""
        for para in paragraphs:
            if buf and len(buf) + len(para) + 1 > max_chars:
                chunks.append((idx, page_num, buf))
                idx += 1
                buf = para
            else:
                buf = f"{buf}\n\n{para}".strip() if buf else para
        if buf:
            chunks.append((idx, page_num, buf))
            idx += 1
    return chunks


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{2,}", text.lower())
    return {w for w in words if w not in STOP_WORDS}


@dataclass(frozen=True)
class RetrievedChunk:
    document_id: str
    title: str
    version_number: int
    page_number: int
    chunk_id: str
    snippet: str
    score: float
    classification: str


def retrieve_authorized_chunks(
    db: Session,
    *,
    tenant_id: str,
    role_code: str,
    question: str,
    top_k: int = 4,
    min_score: float = 0.2,
) -> list[RetrievedChunk]:
    """Pre-filter strictly by tenant_id, indexed status, role ACL, and current acl_version BEFORE scoring."""
    rows = db.execute(
        select(Chunk, Document, DocumentVersion)
        .join(Document, (Document.tenant_id == Chunk.tenant_id) & (Document.id == Chunk.document_id))
        .join(DocumentVersion, (DocumentVersion.tenant_id == Chunk.tenant_id) & (DocumentVersion.id == Chunk.version_id))
        .join(
            DocumentACL,
            (DocumentACL.tenant_id == Document.tenant_id)
            & (DocumentACL.document_id == Document.id)
            & (DocumentACL.role_code == role_code),
        )
        .where(
            Chunk.tenant_id == tenant_id,
            Document.status == "indexed",
            Chunk.acl_version == Document.acl_version,
        )
    ).all()

    q_tokens = _tokenize(question)
    if not q_tokens:
        return []

    scored: list[RetrievedChunk] = []
    q_lower = question.lower().strip()
    for chunk, doc, ver in rows:
        c_tokens = _tokenize(chunk.text)
        title_tokens = _tokenize(doc.title)
        if not c_tokens and not title_tokens:
            continue
        overlap = len(q_tokens & (c_tokens | title_tokens))
        if overlap == 0:
            continue
        score = overlap / len(q_tokens)
        if q_lower and q_lower in chunk.text.lower():
            score = min(1.0, score + 0.35)
        if score >= min_score:
            scored.append(
                RetrievedChunk(
                    document_id=doc.id,
                    title=doc.title,
                    version_number=ver.version_number,
                    page_number=chunk.page_number,
                    chunk_id=chunk.id,
                    snippet=chunk.text[:400],
                    score=round(min(1.0, score), 4),
                    classification=doc.classification,
                )
            )
    scored.sort(key=lambda r: r.score, reverse=True)
    return scored[:top_k]
