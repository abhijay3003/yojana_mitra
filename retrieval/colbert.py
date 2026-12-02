"""Token-level Dice MaxSim retriever (deterministic CPU late-interaction scorer).

NOTE ON HONEST NAMING:
This module does NOT load neural ColBERT weights. It computes deterministic
token-level MaxSim using exact match, substring containment, and character
bigram Dice similarity (`TokenDiceMaxSimRetriever`). Bigram sets are precomputed
at index time for fast CPU inference. The legacy alias `ColBERTRetriever` is
preserved for backward compatibility.
"""

from __future__ import annotations

from typing import Any, Dict, FrozenSet, List, Optional, Tuple

from retrieval.bm25 import scheme_to_text, tokenize


def _bigrams(tok: str) -> FrozenSet[str]:
    if len(tok) < 3:
        return frozenset()
    return frozenset(tok[i : i + 2] for i in range(len(tok) - 1))


def _token_sim_precomp(a: str, ba: FrozenSet[str], b: str, bb: FrozenSet[str]) -> float:
    if a == b:
        return 1.0
    if len(a) >= 4 and len(b) >= 4 and (a in b or b in a):
        return 0.78
    if ba and bb:
        inter = len(ba & bb)
        if inter > 0:
            return (2.0 * inter) / (len(ba) + len(bb))
    return 0.0


class TokenDiceMaxSimRetriever:
    """Deterministic token-level Dice MaxSim retriever over multilingual scheme tokens."""

    def __init__(self, schemes: List[Dict[str, Any]]) -> None:
        self.schemes = schemes
        self.doc_tokens: List[List[str]] = [list(set(tokenize(scheme_to_text(s)))) for s in schemes]
        self.doc_token_bigrams: List[List[Tuple[str, FrozenSet[str]]]] = [
            [(tok, _bigrams(tok)) for tok in toks] for toks in self.doc_tokens
        ]
        self.doc_token_sets: List[FrozenSet[str]] = [frozenset(toks) for toks in self.doc_tokens]

    def score_one(self, query_tokens: List[str], doc_idx: int) -> float:
        dtoks = self.doc_token_bigrams[doc_idx]
        dset = self.doc_token_sets[doc_idx]
        if not query_tokens or not dtoks:
            return 0.0
        total = 0.0
        for qt in query_tokens:
            if qt in dset:
                total += 1.0
                continue
            qbg = _bigrams(qt)
            best = 0.0
            for dt, dbg in dtoks:
                sim = _token_sim_precomp(qt, qbg, dt, dbg)
                if sim > best:
                    best = sim
                    if best >= 0.99:
                        break
            total += best
        return total / len(query_tokens)

    def search(
        self,
        query: str,
        top_k: int = 5,
        state: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[Tuple[Dict[str, Any], float]]:
        q_tokens = tokenize(query)
        scored: List[Tuple[int, float]] = []
        for idx, s in enumerate(self.schemes):
            if state and s["state"] not in (state, "All India"):
                continue
            if category and s["category"].lower() != category.lower():
                continue
            scored.append((idx, self.score_one(q_tokens, idx)))
        scored.sort(key=lambda item: (-item[1], self.schemes[item[0]]["scheme_id"]))
        return [(self.schemes[idx], round(sc, 4)) for idx, sc in scored[:top_k]]


# Backward-compatible alias (NOT neural ColBERT weights)
ColBERTRetriever = TokenDiceMaxSimRetriever
