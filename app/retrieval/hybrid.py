"""Hybrid retrieval: BM25 + vectors merged with reciprocal rank fusion, then reranked."""
from dataclasses import dataclass, field

from app.features import normalize
from app.retrieval.corpus import SEARCHABLE, Chunk
from app.retrieval.keyword import KeywordIndex, tokenize
from app.retrieval.rerank import get_reranker
from app.retrieval.vector_store import VectorIndex

MODES = ("bm25", "vector", "hybrid", "hybrid_rerank")
RRF_K = 60

# Evidence is "strong enough" only if a hit covers this much of the query.
# These numbers were fixed before benchmarking; see reports/retrieval_benchmark.md.
MIN_COVERAGE = 0.3
MIN_MATCHED_TERMS = 2


@dataclass
class Hit:
    chunk: Chunk
    scores: dict = field(default_factory=dict)
    coverage: float = 0.0
    matched_terms: int = 0

    @property
    def strong(self) -> bool:
        return self.coverage >= MIN_COVERAGE and self.matched_terms >= MIN_MATCHED_TERMS


def rrf(rankings: list[list[int]]) -> dict[int, float]:
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, index in enumerate(ranking, start=1):
            fused[index] = fused.get(index, 0.0) + 1.0 / (RRF_K + rank)
    return fused


class HybridRetriever:
    def __init__(self, chunks: list[Chunk], embedder, report: dict | None = None,
                 reranker: str | None = None, qdrant_url: str | None = None):
        if not chunks:
            raise ValueError("The knowledge base is empty")
        self.chunks = chunks
        self.report = report or {}
        self.keyword = KeywordIndex([c.search_text for c in chunks])
        self.vectors = VectorIndex(embedder, chunks, url=qdrant_url)
        self.embedder = embedder
        self.reranker = get_reranker(self.keyword, reranker)

    def _allowed(self, chunk: Chunk, category, source_types, include_deprecated) -> bool:
        return (
            (include_deprecated or chunk.status == SEARCHABLE)
            and (not category or chunk.category == category)
            and (not source_types or chunk.source_type in source_types)
        )

    def search(self, query: str, k: int = 5, mode: str = "hybrid_rerank",
               category: str | None = None, source_types: set[str] | None = None,
               include_deprecated: bool = False, candidates: int = 20) -> list[Hit]:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        allowed = [i for i, c in enumerate(self.chunks)
                   if self._allowed(c, category, source_types, include_deprecated)]
        scores: dict[str, dict[int, float]] = {}

        if mode in ("bm25", "hybrid", "hybrid_rerank"):
            raw = self.keyword.scores(query)
            ranked = sorted((i for i in allowed if raw[i] > 0), key=lambda i: raw[i], reverse=True)
            scores["bm25"] = {i: float(raw[i]) for i in ranked[:candidates]}
        if mode in ("vector", "hybrid", "hybrid_rerank"):
            found = self.vectors.search(query, candidates, category, source_types, include_deprecated)
            scores["vector"] = dict(found)

        if mode in ("hybrid", "hybrid_rerank"):
            fused = rrf([list(scores.get("bm25", {})), list(scores.get("vector", {}))])
            order = sorted(fused, key=fused.get, reverse=True)
            main = fused
        else:
            main = scores["bm25" if mode == "bm25" else "vector"]
            order = sorted(main, key=main.get, reverse=True)

        # Remove near-duplicates (same text) before ranking further.
        unique, seen = [], set()
        for index in order:
            key = normalize(self.chunks[index].text)
            if key not in seen:
                seen.add(key)
                unique.append(index)

        rerank_scores: dict[int, float] = {}
        if mode == "hybrid_rerank" and self.reranker and unique:
            top = unique[:candidates]
            rerank_scores = dict(zip(top, self.reranker.score(query, [self.chunks[i] for i in top]), strict=False))
            unique = sorted(top, key=lambda i: (rerank_scores[i], main[i]), reverse=True)

        query_terms = set(tokenize(query))
        hits = []
        for index in unique[:k]:
            chunk = self.chunks[index]
            cover, matched = self.keyword.coverage(query_terms, set(tokenize(chunk.search_text)))
            detail = {"bm25": scores.get("bm25", {}).get(index),
                      "vector": scores.get("vector", {}).get(index),
                      "rrf": main[index] if mode in ("hybrid", "hybrid_rerank") else None,
                      "rerank": rerank_scores.get(index)}
            hits.append(Hit(chunk, {n: round(v, 4) for n, v in detail.items() if v is not None},
                            round(cover, 3), matched))
        return hits

    def close(self) -> None:
        self.vectors.close()
