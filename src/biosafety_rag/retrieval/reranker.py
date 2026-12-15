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
    # bge-reranker 預設輸出已經是 0~1 的相關機率，直接拿來設拒答門檻
    scores = _model().predict([(question, h.chunk.search_text) for h in hits])
    for h, s in zip(hits, scores):
        h.score = float(s)
    return sorted(hits, key=lambda h: h.score, reverse=True)[:top_n]
