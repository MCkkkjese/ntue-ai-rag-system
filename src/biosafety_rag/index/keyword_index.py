"""步驟 2c：關鍵字索引（BM25）。

中文用 jieba 斷詞，英文用小寫單字；條號（3.2.15）整串保留，
這樣「CBS 3.2.15 是什麼」可以直接命中。
"""
from __future__ import annotations

import pickle
import re

from ..config import path
from ..models import Chunk

TOKEN_RE = re.compile(r"\d+(?:\.\d+)+|[A-Za-z][A-Za-z0-9\-]+|\d+")


def tokenize(text: str) -> list[str]:
    import jieba

    tokens = [t.lower() for t in TOKEN_RE.findall(text)]
    zh = re.sub(r"[A-Za-z0-9\.\-\s]+", " ", text)
    tokens += [t for t in jieba.lcut(zh) if t.strip() and len(t) > 1]
    return tokens


_FILE = "bm25.pkl"


def build(chunks: list[Chunk]) -> None:
    from rank_bm25 import BM25Okapi

    ids = [c.chunk_id for c in chunks]
    doc_of = [c.doc_id for c in chunks]
    bm25 = BM25Okapi([tokenize(c.search_text) for c in chunks])
    with (path("index") / _FILE).open("wb") as f:
        pickle.dump({"ids": ids, "doc_of": doc_of, "bm25": bm25}, f)


_cache: dict | None = None


def _load() -> dict:
    global _cache
    if _cache is None:
        with (path("index") / _FILE).open("rb") as f:
            _cache = pickle.load(f)
    return _cache


def search(query: str, top_k: int, doc_ids: list[str] | None = None) -> list[tuple[str, float]]:
    idx = _load()
    scores = idx["bm25"].get_scores(tokenize(query))
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    out = []
    for i in ranked:
        if doc_ids and idx["doc_of"][i] not in doc_ids:
            continue
        if scores[i] <= 0:
            break
        out.append((idx["ids"][i], float(scores[i])))
        if len(out) >= top_k:
            break
    return out
