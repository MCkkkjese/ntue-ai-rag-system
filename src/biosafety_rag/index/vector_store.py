"""步驟 2b：向量資料庫（Chroma）。"""
from __future__ import annotations

from ..config import path, settings
from ..models import Chunk
from .embedder import embed


def _collection():
    import chromadb

    client = chromadb.PersistentClient(path=str(path("index") / "chroma"))
    return client.get_or_create_collection(
        settings()["vector_store"]["collection"], metadata={"hnsw:space": "cosine"}
    )


def build(chunks: list[Chunk], batch: int = 256) -> None:
    col = _collection()
    for i in range(0, len(chunks), batch):
        part = chunks[i : i + batch]
        col.upsert(
            ids=[c.chunk_id for c in part],
            embeddings=embed([c.search_text for c in part]),
            documents=[c.search_text for c in part],
            metadatas=[{"doc_id": c.doc_id, "lang": c.lang} for c in part],
        )


def search(query: str, top_k: int, doc_ids: list[str] | None = None) -> list[tuple[str, float]]:
    """回傳 [(chunk_id, 相似度)]。doc_ids 可限定只搜某幾份文件。"""
    where = {"doc_id": {"$in": doc_ids}} if doc_ids else None
    res = _collection().query(query_embeddings=embed([query]), n_results=top_k, where=where)
    return [(cid, 1 - dist) for cid, dist in zip(res["ids"][0], res["distances"][0])]
