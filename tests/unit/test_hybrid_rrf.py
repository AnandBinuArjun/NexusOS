"""Unit tests for cosine similarity and Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

import pytest

from app.rag.hybrid import cosine_similarity, reciprocal_rank_fusion


def test_cosine_similarity_properties():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine_similarity([0.0, 0.0], [1.0, 2.0]) == 0.0
    with pytest.raises(ValueError):
        cosine_similarity([1.0], [1.0, 2.0])


def test_rrf_boosts_dual_signal_candidates():
    lexical = ["c1", "c2", "c3"]
    vector = ["c2", "c4", "c1"]
    fused = reciprocal_rank_fusion(lexical, vector, k=60, top_n=4)
    ids = [c.chunk_id for c in fused]
    # c2 appears at rank 2 (lex) and rank 1 (vec), beating c1 (rank 1 + rank 3).
    assert ids[0] == "c2"
    assert ids[1] == "c1"
    assert set(ids) == {"c1", "c2", "c3", "c4"}
