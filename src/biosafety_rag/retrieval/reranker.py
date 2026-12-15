"""步驟 4：重排序（rerank）。用 cross-encoder 把候選重新排名，只留前 N 段。"""
from __future__ import annotations

from functools import lru_cache

from ..config import settings
from ..models import Hit


@lru_cache
def _model():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(settings()["rerank"]["model"])


def rerank(question: str, hits: list[Hit], top_n: int | None = None) -> list[Hit]:
    top_n = top_n or settings()["rerank"]["top_n"]
    if not hits:
        return []
    scores = _model().predict([(question, h.chunk.text) for h in hits], activation_fn=None)
    import math

    for h, s in zip(hits, scores):
        h.score = 1 / (1 + math.exp(-float(s)))  # 轉成 0~1，方便設拒答門檻
    return sorted(hits, key=lambda h: h.score, reverse=True)[:top_n]
