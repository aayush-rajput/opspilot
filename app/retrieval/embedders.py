"""Text embedders. The default needs no download beyond the spaCy model.

OPSPILOT_EMBEDDER:
  spacy                      (default) averaged spaCy word vectors, fully local
  sentence-transformers:<m>  e.g. sentence-transformers:all-MiniLM-L6-v2 (needs
                             `pip install -r requirements-extra.txt` and internet to
                             download the model on first use)
"""
import os
from functools import lru_cache

import numpy as np


def _normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return (matrix / np.where(norms == 0, 1, norms)).astype("float32")


class SpacyEmbedder:
    """Mean of word vectors from en_core_web_md. Simple, fast and weaker than a transformer."""

    name = "spacy:en_core_web_md"

    def __init__(self):
        import spacy

        self.nlp = spacy.load("en_core_web_md")
        self.nlp.select_pipes(disable=self.nlp.pipe_names)
        self.dim = self.nlp.vocab.vectors_length

    def embed(self, texts: list[str]) -> np.ndarray:
        rows = []
        for doc in self.nlp.pipe(texts):
            vectors = [t.vector for t in doc if t.has_vector and not t.is_stop and t.is_alpha]
            rows.append(np.mean(vectors, axis=0) if vectors else np.zeros(self.dim))
        return _normalize(np.vstack(rows))


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # optional dependency

        self.name = f"sentence-transformers:{model_name}"
        self.model = SentenceTransformer(model_name)
        self.dim = self.model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, normalize_embeddings=True).astype("float32")


@lru_cache(maxsize=2)
def get_embedder(spec: str | None = None):
    spec = spec or os.getenv("OPSPILOT_EMBEDDER", "spacy")
    if spec == "spacy":
        return SpacyEmbedder()
    if spec.startswith("sentence-transformers:"):
        return SentenceTransformerEmbedder(spec.split(":", 1)[1])
    raise ValueError(f"Unknown embedder: {spec}")
