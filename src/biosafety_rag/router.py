"""問題分流：依題型決定先走哪一層（三層架構，底下的原文層不動，往上疊）。

| 層       | 擅長的問題                                   |
|----------|----------------------------------------------|
| 原文層   | 查某一條、查數值、指定文件比較、該拒答的題目 |
| 結構化層 | 檢核表、「全部列出來」的題目、數值比對       |
| 綜合層   | 跨文件、跨階段的整體性問題                   |

目前先用關鍵字規則；之後可以換成 LLM 分類。
"""
from __future__ import annotations

import re

LAYER_RAW = "raw"
LAYER_STRUCTURED = "structured"
LAYER_SYNTHESIS = "synthesis"

_STRUCTURED = re.compile(r"全部|列出|清單|檢核|checklist|有哪些|哪些要求|幾項|差多少|數值比|多少\s*(Pa|帕|次)", re.I)
_SYNTHESIS = re.compile(r"整體|跨文件|各文件|各份文件|六份|所有文件|演變|從.*到.*階段|規劃.*流程|概述|總覽", re.I)

DOC_ALIASES = {
    "tw_norm": ["規範"],
    "tw_guide": ["指引"],
    "cbs": ["CBS", "Canadian Biosafety Standard"],
    "cbh": ["CBH", "Handbook", "手冊"],
    "drm": ["DRM", "Design Requirements Manual"],
    "drm_guide": ["Desk Guide"],
}


def route(question: str) -> str:
    if _SYNTHESIS.search(question):
        return LAYER_SYNTHESIS
    if _STRUCTURED.search(question):
        return LAYER_STRUCTURED
    return LAYER_RAW


def mentioned_docs(question: str) -> list[str] | None:
    """問題有指名文件時，只在那幾份文件裡檢索。"""
    found = [d for d, names in DOC_ALIASES.items() if any(n.lower() in question.lower() for n in names)]
    if "drm_guide" in found and "drm" in found:
        # 「DRM Desk Guide」同時含 DRM 字樣：拿掉 Desk Guide 的字樣後還提到 DRM，才是兩份都要
        rest = re.sub(r"(NIH\s+)?(DRM\s+)?Desk Guide", "", question, flags=re.I)
        if "drm" not in rest.lower() and "design requirements manual" not in rest.lower():
            found.remove("drm")
    return found or None
