"""步驟 2a：把文字算成向量（embedding）。

用多語言模型（預設 bge-m3），中文問題和英文條文落在同一個向量空間。
"""
from __future__ import annotations

from functools import lru_cache

from ..config import settings


@lru_cache
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings()["embedding"]["model"])


def embed(texts: list[str]) -> list[list[float]]:
    cfg = settings()["embedding"]
    vecs = _model().encode(
        texts, batch_size=cfg["batch_size"], normalize_embeddings=True, show_progress_bar=len(texts) > 100
    )
    return vecs.tolist()
