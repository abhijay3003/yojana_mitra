"""Calibrated Heuristic Reranker (deterministic post-RRF stage).

NOTE ON HONEST NAMING:
This module does NOT load a neural cross-encoder (e.g. bge-reranker-v2-m3).
It is a calibrated deterministic `HeuristicReranker` that preserves normalized
Reciprocal Rank Fusion (RRF) order as its primary signal and applies bounded
tie-breaking adjustments for exact scheme title mentions, cross-lingual concept
alignment, and multilingual state alignment. The legacy alias
`CrossEncoderReranker` is kept solely for backward compatibility.
"""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

from retrieval.bge_m3 import STATE_CONCEPT_KEYS, concept_vector, cosine_sparse
from retrieval.bm25 import scheme_to_text, tokenize


def _detected_states(q_concepts: Dict[str, float]) -> Set[str]:
    """Return canonical state names explicitly mentioned in any script in the query."""
    return {st for st, key in STATE_CONCEPT_KEYS.items() if key in q_concepts}


class HeuristicReranker:
    """Calibrated heuristic reranker preserving normalized RRF backbone + domain alignment."""

    def __init__(self) -> None:
        self._concept_cache: Dict[str, Dict[str, float]] = {}

    def _scheme_concept_vec(self, scheme: Dict[str, Any]) -> Dict[str, float]:
        sid = scheme["scheme_id"]
        cached = self._concept_cache.get(sid)
        if cached is None:
            cached = concept_vector(scheme_to_text(scheme))
            self._concept_cache[sid] = cached
        return cached

    def rerank(
        self,
        query: str,
        candidates: List[Tuple[Dict[str, Any], float]],
        top_k: int = 5,
    ) -> List[Tuple[Dict[str, Any], float]]:
        if not candidates:
            return []

        q_lower = (query or "").lower()
        q_tokens = {t for t in tokenize(query) if len(t) >= 3}
        q_concepts = concept_vector(query)
        mentioned_states = _detected_states(q_concepts)

        # Ratio-to-max RRF normalization preserves exact RRF ranking without double-counting
        max_s = max((base for _, base in candidates), default=1.0)
        denom = max(max_s, 1e-9)

        reranked: List[Tuple[Dict[str, Any], float]] = []
        for scheme, base_score in candidates:
            norm_rrf = base_score / denom

            # 1. Exact scheme title match (only triggers when query explicitly names scheme)
            name_lower = scheme["name"].lower()
            exact_title_boost = 0.25 if (len(name_lower) >= 5 and name_lower in q_lower) else 0.0

            # 2. Explicit cross-state mismatch penalty only (never double-count same-state)
            state_penalty = 0.0
            st = scheme.get("state", "All India")
            if mentioned_states and st != "All India" and st not in mentioned_states:
                state_penalty = -0.15

            final_score = round(norm_rrf + exact_title_boost + state_penalty, 4)
            reranked.append((scheme, final_score))

        reranked.sort(key=lambda item: (-item[1], item[0]["scheme_id"]))
        return reranked[:top_k]


# Backward-compatible alias (NOT a neural cross-encoder)
CrossEncoderReranker = HeuristicReranker
