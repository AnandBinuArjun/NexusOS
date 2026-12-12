"""Hybrid lexical + vector retrieval helpers (Cosine similarity & Reciprocal Rank Fusion).

Plugs directly into PostgreSQL pgvector `<=>` cosine distance rankings and lexical
keyword/FTS rankings without requiring external dependencies in unit tests.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        raise ValueError("Vectors must be non-empty and have equal dimensions.")
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


@dataclass(frozen=True)
class FusedCandidate:
    chunk_id: str
    rrf_score: float
    lexical_rank: int | None
    vector_rank: int | None


def reciprocal_rank_fusion(
    lexical_ids: list[str],
    vector_ids: list[str],
    *,
    k: int = 60,
    top_n: int = 10,
) -> list[FusedCandidate]:
    """Merge ranked lexical and vector chunk IDs using Reciprocal Rank Fusion."""
    lex_rank = {cid: idx for idx, cid in enumerate(lexical_ids, start=1)}
    vec_rank = {cid: idx for idx, cid in enumerate(vector_ids, start=1)}
    all_ids = set(lex_rank) | set(vec_rank)

    results: list[FusedCandidate] = []
    for cid in all_ids:
        score = 0.0
        lr = lex_rank.get(cid)
        vr = vec_rank.get(cid)
        if lr is not None:
            score += 1.0 / (k + lr)
        if vr is not None:
            score += 1.0 / (k + vr)
        results.append(FusedCandidate(chunk_id=cid, rrf_score=round(score, 6), lexical_rank=lr, vector_rank=vr))

    results.sort(key=lambda c: (-c.rrf_score, c.chunk_id))
    return results[:top_n]
