"""表格處理（白板第 7 點）：讀出每條要求「適用哪些等級」。

台灣規範與 CBS 的要求都排成表格：左邊是條文，右邊幾欄是等級
（BSL-2 … BSL-4 / CL2 … CL4），打 ■ 或字母代表該等級要符合。
純文字抽出來只剩一串「■ ■」，看不出是哪一欄，所以改用 PDF 上的座標：

    1. 找表頭各欄（BSL-2、ABSL-2…）的 x 座標
    2. 找左邊條號（例如 3.3.12）的 y 座標
    3. 同一列（y 差不多）、落在某欄（x 最近）的符號，就是那一欄的標記

結果例如 tw_norm 3.3.12 → {"BSL-4": "■"}，
寫成一行文字「【適用等級】BSL-4」加到段落前面，檢索、重排序、LLM 都看得到。
"""
from __future__ import annotations

import re
from functools import lru_cache

import pymupdf

from ..config import ROOT, doc_meta

# 各文件表頭的欄位名稱（PDF 上的字 → 顯示名稱）
COLUMNS = {
    "tw_norm": {"BSL-2": "BSL-2", "ABSL-2": "ABSL-2", "BSL-3": "BSL-3", "ABSL-3": "ABSL-3", "BSL-4": "BSL-4"},
    "cbs": {"CL2": "CL2", "CL2-": "CL2-Ag", "CL3": "CL3", "CL3-": "CL3-Ag", "CL4": "CL4"},
}

# 符號說明（台灣規範 PDF 第 23 頁、CBS PDF 第 47–48 頁）
MEANING = {
    "tw_norm": {
        "■": "", "W": "實驗工作區", "L": "大規模生產區", "A": "小型動物區",
        "C": "櫃式", "S": "套式（正壓防護衣）",
        "P■": "普利昂蛋白作業", "PL": "普利昂大規模生產區", "PA": "普利昂小型動物區",
    },
    "cbs": {"█": "", "Ρ": "prions only", "P": "prions only", "S": "SSBA only", "Ѕ": "SSBA only", "ΡЅ": "prions/SSBA only",
            "□": "SA zones / large scale only"},
}

CLAUSE_RE = re.compile(r"^\d+\.\d+\.\d+$")
# CBS 的 P／S 在不同頁用了希臘、西里爾、亞美尼亞字母等長得一樣的字
CBS_PRION, CBS_SSBA = set("ΡPР"), set("ЅSՏ")
MARK_RE = re.compile(r"^[■█ΡЅРՏWLACSP/\s\U000E0100-\U000E01EF]+$")


def _normalize(mark: str) -> str:
    mark = re.sub(r"\s+", "", mark)
    if re.search(r"[\U000E0100-\U000E01EF]", mark):   # CBS 的空心方框用變體字元畫
        return "□"
    return mark


@lru_cache(maxsize=None)
def extract(doc_id: str) -> dict[str, dict[str, str]]:
    """回傳 {條號: {欄位: 符號}}；只處理表格頁。"""
    cols_def = COLUMNS[doc_id]
    pdf = pymupdf.open(ROOT / doc_meta(doc_id)["file"])
    result: dict[str, dict[str, str]] = {}
    last_centers = None                     # 表格跨頁時，下一頁沒有表頭，沿用上一頁的欄位位置
    for page in pdf:
        words = page.get_text("words")      # (x0, y0, x1, y1, word, ...)
        # 表頭：同一高度湊齊至少 4 個欄名才算（一頁可能有好幾個表頭；內文偶爾也會出現 CL2）
        by_y: dict[int, list] = {}
        for w in words:
            if w[4] in cols_def and w[0] > 250:
                by_y.setdefault(round(w[1] / 4), []).append(w)
        headers = []                        # [(表頭 y, {欄位: x 中心})]
        for ws in by_y.values():
            if len({w[4] for w in ws}) < 4:
                continue
            centers = {}
            for w in ws:
                x = (w[0] + w[2]) / 2
                if w[4].endswith("-"):      # 「CL2-」「Ag」分兩行，欄中心往右一點
                    x += 6
                centers[cols_def[w[4]]] = x
            headers.append((ws[0][1], centers))
        carried = [(-1.0, last_centers)] if last_centers else []   # 頁首那段屬於上一頁延續的表格
        if headers:
            last_centers = max(headers, key=lambda h: h[0])[1]
        headers = carried + headers
        if not headers:
            continue

        rows = [(w[1], w[4]) for w in words if w[0] < 120 and CLAUSE_RE.match(w[4])]
        if not rows:
            continue
        seen = set()
        for w in words:
            x0, y0, x1, _, text = w[:5]
            if not MARK_RE.match(text):
                continue
            key = (round(x0), round(y0), text)   # 有些 PDF 同一個字疊印兩次
            if key in seen:
                continue
            seen.add(key)
            above = [h for h in headers if h[0] < y0]
            if not above:
                continue
            centers = max(above, key=lambda h: h[0])[1]   # 用正上方最近的表頭
            if x0 < min(centers.values()) - 30:
                continue
            # 同一列：找 y 最接近的條號
            y, clause = min(rows, key=lambda r: abs(r[0] - y0))
            if not -8 <= y0 - y <= 14:       # 符號可能比條號略低半行
                continue
            col = min(centers, key=lambda c: abs(centers[c] - (x0 + x1) / 2))
            if abs(centers[col] - (x0 + x1) / 2) > 28:
                continue
            mark = _normalize(text)
            marks = result.setdefault(clause, {})
            if mark not in marks.get(col, ""):     # 同一欄重複印的符號只記一次
                marks[col] = marks.get(col, "") + mark
    return result


def describe(doc_id: str, marks: dict[str, str]) -> str:
    """{"BSL-3": "■", "BSL-4": "S"} → 「【適用等級】BSL-3；BSL-4（S＝套式（正壓防護衣））」"""
    order = list(COLUMNS[doc_id].values())
    parts = []
    for col in sorted(marks, key=order.index):
        m = marks[col]
        if m in ("■", "█"):
            parts.append(col)
        elif doc_id == "cbs":
            kinds = [n for n, chars in (("prions", CBS_PRION), ("SSBA", CBS_SSBA)) if set(m) & chars]
            parts.append(f"{col}（只限 {'／'.join(kinds)} 作業）" if kinds else col)
            continue
        else:
            note = "、".join(MEANING[doc_id].get(t, t) for t in m.split("/") if t)
            parts.append(f"{col}（{m}＝{note}）")
    not_apply = [c for c in order if c not in marks]
    s = "【適用等級】" + "；".join(parts)
    if not_apply:
        s += "。不適用：" + "、".join(not_apply)
    return s


def applies_to(doc_id: str, clause: str | None) -> str | None:
    if doc_id not in COLUMNS or not clause:
        return None
    marks = extract(doc_id).get(clause)
    return describe(doc_id, marks) if marks else None


# ── 圖片：PDF 的圖沒辦法變成文字，抽出來只剩圖中標籤（例如「HEPA」「排氣」）。
#    做法：認出「圖說」那一段，標成【圖】，回答時提醒使用者點開原頁看圖。
FIGURE_RE = re.compile(r"(示意圖|平面圖|配置圖|流程圖|^Figure\s+\d)", re.M)


def annotate(chunks) -> None:
    """切塊後呼叫：把適用等級／圖的提示寫進 chunk.applies。"""
    for c in chunks:
        notes = []
        a = applies_to(c.doc_id, c.clause)
        # 同一條在台灣規範會出現兩次（要求表格＋後面的註釋），兩段都標上
        if a:
            notes.append(a)
        m = FIGURE_RE.search(c.text[:200])
        if m:
            notes.append("【圖】本段附有圖，圖裡的內容只抽得到標籤文字，請看 PDF 原頁")
        c.applies = "\n".join(notes) or None
