"""Semantic cache -- the cost-saving half of OpsGate.

A real implementation (embedding cosine similarity, conservative threshold)
plus a deliberately broken stand-in (lexical overlap, prone to false
positives) built specifically so the adversarial test proves the real one
actually discriminates -- the exact "prove the test bites" pattern used
throughout GroundedAsk.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

_MODEL_NAME = "BAAI/bge-small-en-v1.5"
_embedding_model = None  # lazy singleton, loaded on first real use


def _get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        from fastembed import TextEmbedding

        _embedding_model = TextEmbedding(model_name=_MODEL_NAME)
    return _embedding_model


def _embed(texts: list[str]) -> np.ndarray:
    model = _get_embedding_model()
    return np.array(list(model.embed(texts)))


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-9
    return float(np.dot(a, b) / denom)


@dataclass
class CacheEntry:
    prompt: str
    response: str
    embedding: np.ndarray = field(repr=False)


class SemanticCache:
    """Real implementation: embedding cosine similarity, fixed threshold.

    DESIGN.md's rationale for this threshold choice and for rejecting
    LLM-judged cache equivalence lives there, not duplicated here.
    """

    def __init__(self, similarity_threshold: float = 0.93) -> None:
        self.similarity_threshold = similarity_threshold
        self._entries: list[CacheEntry] = []

    def lookup(self, prompt: str) -> str | None:
        if not self._entries:
            return None
        query_emb = _embed([prompt])[0]
        best_entry = None
        best_score = -1.0
        for entry in self._entries:
            score = _cosine_similarity(query_emb, entry.embedding)
            if score > best_score:
                best_score = score
                best_entry = entry
        if best_entry is not None and best_score >= self.similarity_threshold:
            return best_entry.response
        return None

    def store(self, prompt: str, response: str) -> None:
        embedding = _embed([prompt])[0]
        self._entries.append(CacheEntry(prompt=prompt, response=response, embedding=embedding))

    def __len__(self) -> int:
        return len(self._entries)


class BrokenSemanticCache:
    """Deliberately broken: matches on bare lexical token overlap.

    Built only to prove RISKS.md's Scenario 1 adversarial test actually
    discriminates -- it must fail against this class and pass against the
    real SemanticCache above. Never used in the real gateway path.
    """

    def __init__(self, overlap_threshold: float = 0.5) -> None:
        self.overlap_threshold = overlap_threshold
        self._entries: list[tuple[set[str], str]] = []

    def _tokens(self, text: str) -> set[str]:
        return set(text.lower().split())

    def lookup(self, prompt: str) -> str | None:
        query_tokens = self._tokens(prompt)
        for stored_tokens, response in self._entries:
            if not query_tokens or not stored_tokens:
                continue
            overlap = len(query_tokens & stored_tokens) / len(query_tokens | stored_tokens)
            if overlap >= self.overlap_threshold:
                return response
        return None

    def store(self, prompt: str, response: str) -> None:
        self._entries.append((self._tokens(prompt), response))
