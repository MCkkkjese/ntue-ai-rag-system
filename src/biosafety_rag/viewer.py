"""把引用的 PDF 頁面轉成圖片，並把引述的原文標成黃色，讓使用者「點開看到原文」。"""
from __future__ import annotations

import re

import pymupdf

from .config import ROOT, doc_meta


def _find_quote(page: "pymupdf.Page", quote: str) -> list:
    """在頁面上找引述文字。PDF 的換行會打斷長句，找不到就逐步縮短再找。"""
    q = re.sub(r"\s+", " ", quote).strip()
    for length in (len(q), 60, 30, 15, 8):
        part = q[:length].strip()
        if len(part) < 4:
            break
        rects = page.search_for(part)
        if rects:
            return rects
    return []


def render_page(doc_id: str, page_no: int, quote: str | None = None, zoom: float = 1.6) -> tuple[bytes, bool]:
    """回傳 (PNG 圖片, 是否有標到引文)。page_no 是 PDF 檔的第幾頁（從 1 開始）。"""
    pdf = pymupdf.open(ROOT / doc_meta(doc_id)["file"])
    page = pdf[max(1, min(page_no, pdf.page_count)) - 1]
    found = False
    if quote:
        for rect in _find_quote(page, quote):
            page.add_highlight_annot(rect)
            found = True
    png = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")
    pdf.close()
    return png, found
