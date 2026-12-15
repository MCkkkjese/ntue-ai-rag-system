"""從原文層的 chunk 整理出要求清單、數值參數。

TODO（專題進度）：
1. requirements：clause chunker 切出來的每一條（tw_norm、cbs）直接轉成一列。
2. parameters：用 LLM 從條文抽出「名稱／數值／單位／條件」，人工審核後寫入。
3. clause_links：台灣規範引用 CBS 的地方、Desk Guide 對應 DRM 的章節。
"""
from __future__ import annotations

from ..ingest import load_chunks
from .db import connect

CLAUSE_DOCS = {"tw_norm", "cbs"}


def load_requirements() -> int:
    rows = [
        (c.doc_id, c.clause, c.heading, c.text, c.applies, c.page_start, c.chunk_id)
        for c in load_chunks()
        if c.doc_id in CLAUSE_DOCS and c.clause
    ]
    with connect() as conn:
        conn.execute("DELETE FROM requirements")
        conn.executemany(
            "INSERT INTO requirements (doc_id, clause, topic, text, applies_to, page, chunk_id) "
            "VALUES (?,?,?,?,?,?,?)",
            rows,
        )
    return len(rows)


def extract_parameters() -> int:
    raise NotImplementedError("用 LLM 抽取數值參數，人工審核後寫入 parameters 表")
