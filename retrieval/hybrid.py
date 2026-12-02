"""Hybrid Retrieval Pipeline (P4): BM25 + Concept-Vector/Char-Ngram + Token Dice MaxSim -> RRF -> Heuristic Reranker.

All stages run deterministically on CPU (< 8 GB RAM). Pass `use_dense_e5=True`
to optionally enable `intfloat/multilingual-e5-small` via `sentence-transformers`
when installed.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from retrieval.bge_m3 import ConceptVectorCharNgramEncoder
from retrieval.bm25 import BM25Retriever
from retrieval.colbert import TokenDiceMaxSimRetriever
from retrieval.reranker import HeuristicReranker
from retrieval.rrf import reciprocal_rank_fusion


class HybridRetriever:
    """Unified 4-stage CPU retrieval stack with layer-wise ablation support."""

    def __init__(self, schemes: List[Dict[str, Any]], use_dense_e5: bool = False) -> None:
        self.schemes = schemes
        self.bm25 = BM25Retriever(schemes)
        self.concept_encoder = ConceptVectorCharNgramEncoder(schemes, use_dense_e5=use_dense_e5)
        self.maxsim = TokenDiceMaxSimRetriever(schemes)
        self.reranker = HeuristicReranker()
        # Backward-compatible attribute aliases
        self.bge_m3 = self.concept_encoder
        self.colbert = self.maxsim

    @property
    def dense_e5_active(self) -> bool:
        return self.concept_encoder.dense_e5_active

    @property
    def dense_e5_model_name(self) -> Optional[str]:
        return self.concept_encoder.dense_e5_model_name

    def search(
        self,
        query: str,
        top_k: int = 5,
        state: Optional[str] = None,
        category: Optional[str] = None,
        mode: str = "full",
    ) -> List[Tuple[Dict[str, Any], float]]:
        """Retrieve top-k schemes under ablation mode: bm25 | concept_vector (or bge_m3) | rrf | full."""
        if mode == "bm25":
            return self.bm25.search(query, top_k=top_k, state=state, category=category)
        if mode in ("bge_m3", "concept_vector"):
            return self.concept_encoder.search(query, top_k=top_k, state=state, category=category)

        r_bm25 = self.bm25.search(query, top_k=20, state=state, category=category)
        r_vec = self.concept_encoder.search(query, top_k=20, state=state, category=category)
        r_ms = self.maxsim.search(query, top_k=20, state=state, category=category)
        fused = reciprocal_rank_fusion([r_bm25, r_vec, r_ms], weights=[1.0, 1.55, 0.85], top_k=15)

        if mode == "rrf":
            return fused[:top_k]
        return self.reranker.rerank(query, fused, top_k=top_k)
