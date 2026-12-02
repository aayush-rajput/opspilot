"""Dense vector search in Qdrant (embedded in-memory mode, or a server via QDRANT_URL)."""
import os
import uuid

from qdrant_client import QdrantClient, models

from app.retrieval.corpus import SEARCHABLE, Chunk


class VectorIndex:
    def __init__(self, embedder, chunks: list[Chunk], url: str | None = None):
        self.embedder = embedder
        self.chunks = chunks
        url = url or os.getenv("QDRANT_URL")
        self.client = QdrantClient(url=url) if url else QdrantClient(":memory:")
        # A unique name per build, so a shared server never mixes two corpus versions.
        self.collection = f"opspilot_{uuid.uuid4().hex[:10]}"
        self.client.create_collection(
            self.collection,
            vectors_config=models.VectorParams(size=embedder.dim, distance=models.Distance.COSINE),
        )
        vectors = embedder.embed([c.search_text for c in chunks])
        self.client.upsert(
            self.collection,
            points=[
                models.PointStruct(
                    id=i, vector=vectors[i].tolist(),
                    payload={"category": c.category, "status": c.status,
                             "source_type": c.source_type, "source_id": c.source_id},
                )
                for i, c in enumerate(chunks)
            ],
        )

    def search(self, query: str, limit: int, category: str | None = None,
               source_types: set[str] | None = None,
               include_deprecated: bool = False) -> list[tuple[int, float]]:
        must = []
        if not include_deprecated:
            must.append(models.FieldCondition(key="status", match=models.MatchValue(value=SEARCHABLE)))
        if category:
            must.append(models.FieldCondition(key="category", match=models.MatchValue(value=category)))
        if source_types:
            must.append(models.FieldCondition(
                key="source_type", match=models.MatchAny(any=sorted(source_types))))
        vector = self.embedder.embed([query])[0].tolist()
        result = self.client.query_points(
            self.collection, query=vector, limit=limit,
            query_filter=models.Filter(must=must) if must else None,
        )
        return [(int(p.id), float(p.score)) for p in result.points]

    def close(self) -> None:
        self.client.close()
