"""從原文層的 chunk 整理出要求清單、數值參數。

1. requirements：clause chunker 切出來的每一條（tw_norm、cbs）直接轉成一列，含適用等級。
2. parameters：用 LLM 從含數字的條文抽出「名稱／數值／單位／條件」，
   引述要能在原文逐字找到才收；結果存 parameters.json 給人審核（reviewed 欄位）。
3. clause_links：見 links.py。
"""
from __future__ import annotations

import json
import re

from ..config import ROOT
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


UNIT_RE = re.compile(
    r"\d\s*(Pa|ACH|air changes|°C|℃|%|μm|µm|mm|in\.? ?w\.?g|wg|fpm|ft/min|m/s|minutes?|min\b|hours?|"
    r"小時|分鐘|天|days?|psi|kPa|lux|dB|次)", re.I)
CONTAINMENT_RE = re.compile(r"BSL-3|ABSL-3|biocontainment|containment", re.I)
PARAM_FILE = ROOT / "data" / "structured" / "parameters.json"   # 人工審核用：可直接改這個檔再重新載入

PARAM_SYSTEM = """你從法規條文中抽出「數值參數」。只抽條文裡明確寫出的數字，不可推測。
每個參數輸出：
  clause（條號，照段落標示）、name（參數名稱，繁體中文，例如「BSL-3 最低換氣次數」）、
  value（數字）、value_max（範圍上限，沒有就 null）、unit（單位，例如 ACH、Pa、°C、天、%）、
  condition（適用條件，繁體中文，例如「BSL-3 實驗室，含無人時段」；沒有就 null）、
  quote（從原文逐字複製、含該數字的一小段，20～80 字元）。
條號、年份、頁碼、章節編號、標準編號（例如 NSF/ANSI 49、CNS 15970）都不是參數。
只輸出 JSON：{"parameters": [ ... ]}；沒有參數就輸出 {"parameters": []}。"""


def parameter_candidates() -> list:
    out = []
    for c in load_chunks():
        if not c.clause or not UNIT_RE.search(c.text):
            continue
        if c.doc_id in ("tw_norm", "cbs", "drm_guide") or (
                c.doc_id == "drm" and CONTAINMENT_RE.search(c.text)):
            out.append(c)
    return out


def extract_parameters(llm=None, batch: int = 6) -> int:
    """用 LLM 從含數字的條文抽參數 → 寫 parameters.json（給人審核）→ 載入資料庫。"""
    from ..generation.llm import ask_text

    chunks = parameter_candidates()
    rows: list[dict] = []
    for i in range(0, len(chunks), batch):
        part = chunks[i : i + batch]
        prompt = "\n\n".join(
            f'<passage doc_id="{c.doc_id}" clause="{c.clause}" page="{c.page_start}">\n{c.text}\n</passage>'
            for c in part)
        raw = ask_text(prompt, system=PARAM_SYSTEM, llm=llm)
        m = re.search(r"\{.*\}", raw, re.S)
        try:
            found = json.loads(m.group(0))["parameters"] if m else []
        except (json.JSONDecodeError, KeyError):
            found = []
        by_clause = {c.clause: c for c in part}
        for p in found:
            c = by_clause.get(str(p.get("clause")))
            if not c or p.get("value") is None:
                continue
            # 只收引述真的出現在原文、而且含數字的（避免模型編造）
            q = re.sub(r"\s+", " ", str(p.get("quote") or ""))
            if not q or q not in re.sub(r"\s+", " ", c.text) or not re.search(r"\d", q):
                continue
            rows.append({"doc_id": c.doc_id, "clause": c.clause, "name": p.get("name"),
                         "value": p.get("value"), "value_max": p.get("value_max"),
                         "unit": p.get("unit"), "condition": p.get("condition"),
                         "quote": q, "page": c.page_start, "chunk_id": c.chunk_id,
                         "reviewed": False})
        print(f"  {min(i + batch, len(chunks))}/{len(chunks)} 段，累計 {len(rows)} 個參數")
    PARAM_FILE.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return load_parameters()


def load_parameters() -> int:
    """把 parameters.json 載入資料庫（人工改過 JSON 後可以只跑這個）。"""
    if not PARAM_FILE.exists():
        return 0
    rows = json.loads(PARAM_FILE.read_text(encoding="utf-8"))
    with connect() as conn:
        conn.execute("DELETE FROM parameters")
        conn.executemany(
            "INSERT INTO parameters (doc_id, clause, name, value, value_max, unit, condition, page, chunk_id) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            [(r["doc_id"], r["clause"], r["name"], _num(r["value"]), _num(r.get("value_max")),
              r.get("unit"), r.get("condition"), r.get("page"), r.get("chunk_id")) for r in rows])
    return len(rows)


def _num(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
