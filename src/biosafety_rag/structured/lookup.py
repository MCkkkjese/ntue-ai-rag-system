"""結構化層的查詢：「全部列出來」「檢核表」「數值比對」這類題目，
前 5 段一定放不下，所以直接到資料庫把所有符合的條文、參數撈出來。"""
from __future__ import annotations

import re

import jieba

from .db import query

ZH_STOP = set("""
列出 所有 全部 哪些 什麼 有關 相關 要求 規定 條文 規範 指引 台灣 我國 請 整理 成 檢核表 清單 依 依據 根據
一下 中 的 與 和 及 或 是 有 跟 對 在 要 嗎 呢 多少 幾項 項目 實驗室 生物 安全 一個 哪個 每個 比較 差 差多少 數值
""".split())
EN_STOP = set("""
list all every which what requirements requirement related about regarding under according the and for with
that this from into please checklist must shall should laboratory laboratories canadian biosafety standard
""".split())


def zh_keywords(question: str) -> list[str]:
    words = [w.strip() for w in jieba.cut(question)]
    return [w for w in words if len(w) >= 2 and w not in ZH_STOP and re.search(r"[一-鿿A-Za-z]", w)]


def en_keywords(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    return [w for w in dict.fromkeys(words) if w not in EN_STOP]


def find_requirements(question: str, english: str | None, doc_ids: list[str] | None,
                      limit: int = 15) -> list[dict]:
    """在 requirements 表找符合關鍵字的條文。中文文件用中文關鍵字、英文文件用英文翻譯的關鍵字。"""
    rows: list[dict] = []
    plans = [("tw_norm", zh_keywords(question))]
    if english:
        plans.append(("cbs", en_keywords(english)))
    for doc, kws in plans:
        if not kws or (doc_ids and doc not in doc_ids):
            continue
        # 先要求全部關鍵字都出現；沒有結果就放寬到一半
        for need in (len(kws), max(1, (len(kws) + 1) // 2)):
            cond = " + ".join(["(text LIKE ?)"] * len(kws))
            found = query(
                f"SELECT doc_id, clause, chunk_id, applies_to, ({cond}) AS score FROM requirements "
                f"WHERE doc_id=? AND applies_to IS NOT NULL AND ({cond}) >= ? "
                f"GROUP BY clause ORDER BY score DESC, req_id LIMIT ?",
                tuple(f"%{k}%" for k in kws) + (doc,) + tuple(f"%{k}%" for k in kws) + (need, limit))
            if found:
                rows += found
                break
    return rows


def find_parameters(question: str, english: str | None, limit: int = 10) -> list[dict]:
    kws = zh_keywords(question) + (en_keywords(english) if english else [])
    if not kws:
        return []
    cond = " + ".join(["(name LIKE ? OR condition LIKE ?)"] * len(kws))
    args = tuple(x for k in kws for x in (f"%{k}%", f"%{k}%"))
    return query(f"SELECT *, ({cond}) AS score FROM parameters WHERE ({cond}) > 0 "
                 f"ORDER BY score DESC LIMIT ?", args + args + (limit,))
