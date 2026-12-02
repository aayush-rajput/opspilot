"""Rerankers.

OPSPILOT_RERANKER:
  lexical (default)            IDF-weighted term coverage. A heuristic, NOT a cross-encoder.
  cross-encoder:<model>        e.g. cross-encoder:cross-encoder/ms-marco-MiniLM-L-6-v2
                               (needs requirements-extra.txt and internet for the first download)
  none
"""
import os

from app.retrieval.corpus import Chunk
from app.retrieval.keyword import KeywordIndex, tokenize


class LexicalReranker:
    name = "lexical-coverage"

    def __init__(self, keyword: KeywordIndex):
        self.keyword = keyword

    def score(self, query: str, chunks: list[Chunk]) -> list[float]:
        query_terms = set(tokenize(query))
        scores = []
        for chunk in chunks:
            whole, _ = self.keyword.coverage(query_terms, set(tokenize(chunk.search_text)))
            head, _ = self.keyword.coverage(query_terms, set(tokenize(chunk.section)))
            scores.append(0.7 * whole + 0.3 * head)
        return scores


class CrossEncoderReranker:
    def __init__(self, model_name: str):
        from sentence_transformers import CrossEncoder  # optional dependency

        self.name = f"cross-encoder:{model_name}"
        self.model = CrossEncoder(model_name)

    def score(self, query: str, chunks: list[Chunk]) -> list[float]:
        return [float(s) for s in self.model.predict([(query, c.search_text) for c in chunks])]


def get_reranker(keyword: KeywordIndex, spec: str | None = None):
    spec = spec or os.getenv("OPSPILOT_RERANKER", "lexical")
    if spec == "lexical":
        return LexicalReranker(keyword)
    if spec == "none":
        return None
    if spec.startswith("cross-encoder:"):
        return CrossEncoderReranker(spec.split(":", 1)[1])
    raise ValueError(f"Unknown reranker: {spec}")
