"""條文對應關係（講義紅框「文件之間還有關係」）→ clause_links 表。

1. Desk Guide → DRM（explains）：
   Desk Guide 是 DRM 的摘要，章節編號沿用 DRM；同一個編號、或內文寫「Section 6.6.3」的，就對應過去。
2. 台灣規範 ↔ CBS（equivalent）：
   台灣規範的要求表格是參考 CBS 改寫的，但條號不同（台灣 3.3.12 ≈ CBS 3.2.15）。
   用 bge-m3（中英文同一個向量空間）算兩邊每條要求的相似度，互相是對方最像的那條、
   而且相似度夠高才算對應。結果存 clause_links.json，可以人工刪改後重新載入。
"""
from __future__ import annotations

import json
import re

import numpy as np

from ..config import ROOT
from ..ingest import load_chunks
from .db import connect

LINK_FILE = ROOT / "data" / "structured" / "clause_links.json"
MIN_SIM = 0.72


def _requirement_chunks(doc_id: str):
    """每條要求取一段（台灣規範取要求表格那段，不取後面的註釋）。"""
    seen, out = set(), []
    for c in load_chunks():
        if c.doc_id == doc_id and c.clause and c.clause.count(".") == 2 and c.clause not in seen:
            seen.add(c.clause)
            out.append(c)
    return out


def guide_links() -> list[dict]:
    drm_clauses = {c.clause for c in load_chunks() if c.doc_id == "drm" and c.clause}
    links = {}
    for c in load_chunks():
        if c.doc_id != "drm_guide":
            continue
        targets = set(re.findall(r"Section\s+(\d+(?:\.\d+)+)", c.text))
        if c.clause and c.clause.count(".") >= 1:
            targets.add(c.clause)
        for t in targets & drm_clauses:
            key = (c.clause or "", t)
            if key[0]:
                links[key] = {"from_doc": "drm_guide", "from_clause": key[0], "to_doc": "drm",
                              "to_clause": t, "relation": "explains", "note": "Desk Guide 摘要"}
    return list(links.values())


def tw_cbs_links() -> list[dict]:
    from ..index.embedder import embed

    tw, cbs = _requirement_chunks("tw_norm"), _requirement_chunks("cbs")
    a = np.array(embed([c.text for c in tw]))
    b = np.array(embed([c.text.split("\n\n")[0][:600] for c in cbs]))
    sim = a @ b.T                                   # 向量已正規化 → 內積就是 cosine
    best_b, best_a = sim.argmax(1), sim.argmax(0)
    links = []
    for i, j in enumerate(best_b):
        s = float(sim[i, j])
        if best_a[j] == i and s >= MIN_SIM:          # 互相最像，才算對應
            links.append({"from_doc": "tw_norm", "from_clause": tw[i].clause,
                          "to_doc": "cbs", "to_clause": cbs[j].clause,
                          "relation": "equivalent", "note": f"向量相似度 {s:.2f}"})
    return links


def build_links() -> int:
    rows = guide_links() + tw_cbs_links()
    LINK_FILE.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return load_links()


def load_links() -> int:
    if not LINK_FILE.exists():
        return 0
    rows = json.loads(LINK_FILE.read_text(encoding="utf-8"))
    with connect() as conn:
        conn.execute("DELETE FROM clause_links")
        conn.executemany(
            "INSERT OR REPLACE INTO clause_links VALUES (:from_doc,:from_clause,:to_doc,:to_clause,:relation,:note)",
            rows)
    return len(rows)


def related(doc_id: str, clause: str | None) -> list[tuple[str, str, str]]:
    """查某條的對應條文（雙向）→ [(doc_id, clause, relation)]。"""
    if not clause:
        return []
    from .db import query

    out = query("SELECT to_doc AS d, to_clause AS c, relation AS r FROM clause_links "
                "WHERE from_doc=? AND from_clause=?", (doc_id, clause))
    out += query("SELECT from_doc AS d, from_clause AS c, relation AS r FROM clause_links "
                 "WHERE to_doc=? AND to_clause=?", (doc_id, clause))
    return [(r["d"], r["c"], r["r"]) for r in out]
