"""步驟 3：混合檢索。

關鍵字（BM25）和向量各找一批候選，用 RRF 合併。針對講義提到的兩個問題：
- 分布很偏：DRM 一份就佔 61% chunk → per_doc_cap 限制每份文件的候選數，
  並依 authority（強制／採用之標準／指引）加權，讓台灣規範擠得進前幾名。
- 中英落差：中文問題另外翻成英文再搜一次（query_translate）。
"""
from __future__ import annotations

from collections import defaultdict

from ..config import documents, settings
from ..ingest import load_chunks
from ..index import keyword_index, vector_store
from ..models import Chunk, Hit
from ..generation.llm import LLMConfig
from .query_translate import expand_query

_chunks: dict[str, Chunk] | None = None


def _chunk_map() -> dict[str, Chunk]:
    global _chunks
    if _chunks is None:
        _chunks = {c.chunk_id: c for c in load_chunks()}
    return _chunks


def rrf_merge(ranked_lists: dict[str, list[tuple[str, float]]], k: int) -> dict[str, tuple[float, list[str]]]:
    fused: dict[str, float] = defaultdict(float)
    found_by: dict[str, set[str]] = defaultdict(set)
    for name, ranked in ranked_lists.items():
        for rank, (cid, _) in enumerate(ranked):
            fused[cid] += 1.0 / (k + rank + 1)
            found_by[cid].add(name.split(":")[0])
    return {cid: (s, sorted(found_by[cid])) for cid, s in fused.items()}


def _heading_only(text: str) -> bool:
    """只有一兩行標題、沒有句子的段落（例如 DRM 目錄裡的「6.6.3 Ventilation Rates in」）。"""
    import re

    t = re.sub(r"^\s*[\d.]+\s*", "", text.strip())   # 先拿掉開頭條號，條號裡的點不算句子
    return len(t) < 80 and t.count("\n") <= 1 and not any(p in t for p in "。.；;：:")


def retrieve(question: str, doc_ids: list[str] | None = None, llm: LLMConfig | None = None,
             queries: list[str] | None = None) -> list[Hit]:
    """queries：直接指定要搜的句子（例如評測時自備英文版），就不呼叫 LLM 翻譯。"""
    cfg = settings()["retrieval"]
    weights = documents()["authority_weight"]
    chunks = _chunk_map()

    lists: dict[str, list[tuple[str, float]]] = {}
    if queries is None:
        queries = expand_query(question, llm) if cfg["translate_query"] else [question]
    for i, q in enumerate(queries):
        lists[f"bm25:{i}"] = keyword_index.search(q, cfg["keyword_top_k"], doc_ids)
        lists[f"vector:{i}"] = vector_store.search(q, cfg["vector_top_k"], doc_ids)

    fused = rrf_merge(lists, cfg["rrf_k"])
    hits = [
        Hit(chunk=chunks[cid], score=s * weights.get(chunks[cid].authority, 1.0), sources=src)
        for cid, (s, src) in fused.items()
        if cid in chunks
    ]
    hits.sort(key=lambda h: h.score, reverse=True)

    # 每份文件最多 per_doc_cap 筆
    per_doc: dict[str, int] = defaultdict(int)
    capped = []
    for h in hits:
        if _heading_only(h.chunk.text):
            continue  # 目錄頁只有標題、沒有內文，會把真正的條文擠出前幾名
        if per_doc[h.chunk.doc_id] < cfg["per_doc_cap"]:
            capped.append(h)
            per_doc[h.chunk.doc_id] += 1
    return capped
