"""步驟 1：切塊（chunking）。

講義「四、資料怎麼切」的三種切法：
- clause_chunker：依條號切，一條一個要求（台灣規範、台灣指引、CBS）
- section_chunker：依章節標題切，說明文字（DRM、CBH、Desk Guide）
- fixed_chunker：固定長度＋重疊，當作對照組／退路
每個 chunk 都保留 doc_id、條號、頁碼，之後引用檢查才查得到。
"""
from __future__ import annotations

import re

from ..config import doc_meta, settings
from ..models import Chunk, Page

# 行首條號：3.2.15、5.3.6、第三章、一、（一）
CLAUSE_RE = re.compile(r"^\s*(\d+(?:\.\d+){1,4})(?:\s+(.*))?$")
ZH_CHAPTER_RE = re.compile(r"^\s*(第[一二三四五六七八九十百]+[章節條])\s*(.*)$")
# DRM: "Section 1.9" 之類的章節標題
SECTION_RE = re.compile(r"^\s*(?:Section|Chapter)\s+(\d+(?:\.\d+)*)\s*[:：]?\s*(.*)$", re.I)
# 說明文件的小節：至少三層編號＋大寫開頭的標題（避免把表格裡的 1.5、12.5 當成標題）
SUBSECTION_RE = re.compile(r"^\s*(\d+\.\d+\.\d+(?:\.\d+)*)\s+([A-Z][A-Za-z].*)$")
# 兩層小節（例如 CBH「8.1 Training Needs and Objectives」）：標題開頭大寫、不以句點結尾，
# 而且章號要和目前所在的章一致，才不會把表格裡的 2.5 之類數字當成小節
SUBSECTION2_RE = re.compile(r"^\s*(\d+\.\d+)\s+([A-Z][A-Za-z][^.]{2,80})$")
LONE_NUM_RE = re.compile(r"^\s*\d+\.\d+\s*$")
TITLE_RE = re.compile(r"^\s*[A-Z][A-Za-z][^.]{2,80}$")

# 頁首頁尾雜訊（每頁重複出現的文字）
NOISE_RE = re.compile(
    r"^\s*(\d+|Canadian Biosafety Standard|Canadian Biosafety Handbook.*|"
    r"NIH Design Requirements Manual Rev\. 2\.1.*|"
    r"Section \d+(?:\.\d+)*:.*)\s*$"   # DRM 每頁頁首「Section 1.8: Sustainable Design」
)
# 目錄行（點點引導線＋頁碼），不能當成章節標題
TOC_RE = re.compile(r"(\.{5,}|…{3,})\s*\d*\s*$")


def _lines(pages: list[Page]):
    for p in pages:
        for line in p.text.splitlines():
            if line.strip() and not NOISE_RE.match(line) and not TOC_RE.search(line):
                yield p.page, line.rstrip()


def _split_long(lines: list[tuple[int, str]], max_chars: int) -> list[list[tuple[int, str]]]:
    """把 (頁碼, 行) 串依行邊界切成不超過 max_chars 的幾段，頁碼跟著行走。"""
    pieces, buf, size = [], [], 0
    for page, line in lines:
        # 單行超長（少見）就硬切
        for i in range(0, max(len(line), 1), max_chars):
            seg = line[i : i + max_chars]
            if buf and size + len(seg) > max_chars:
                pieces.append(buf)
                buf, size = [], 0
            buf.append((page, seg))
            size += len(seg) + 1
    if buf:
        pieces.append(buf)
    return pieces


def _make_chunks(doc_id: str, blocks: list[dict]) -> list[Chunk]:
    meta = doc_meta(doc_id)
    cfg = settings()["chunking"]
    chunks: list[Chunk] = []
    for b in blocks:
        lines = [(pg, ln) for pg, ln in b["lines"] if ln.strip()]
        if not lines:
            continue
        text = "\n".join(ln for _, ln in lines)
        if chunks and len(text) < cfg["min_chars"] and b["clause"] is None:
            chunks[-1].text += "\n" + text
            chunks[-1].page_end = lines[-1][0]
            continue
        for i, piece in enumerate(_split_long(lines, cfg["max_chars"])):
            key = b["clause"] or f"p{piece[0][0]}"
            suffix = f"-{i + 1}" if i else ""
            chunks.append(
                Chunk(
                    chunk_id=f"{doc_id}::{key}{suffix}::{len(chunks)}",
                    doc_id=doc_id,
                    clause=b["clause"],
                    heading=b["heading"],
                    page_start=piece[0][0],
                    page_end=piece[-1][0],
                    text="\n".join(ln for _, ln in piece),
                    lang=meta["lang"],
                    authority=meta["authority"],
                )
            )
    return chunks


def _split_by(pattern_list, doc_id: str, pages: list[Page]) -> list[Chunk]:
    blocks: list[dict] = []
    cur = None
    lines = list(_lines(pages))
    for i, (page, line) in enumerate(lines):
        r_m = next(((r, r.match(line)) for r in pattern_list if r.match(line)), (None, None))
        r, m = r_m
        # 小節號單獨一行、標題在下一行（CBH 常見）：「8.1」＋「Training Needs and Objectives」
        if not m and SUBSECTION2_RE in pattern_list and LONE_NUM_RE.match(line) and i + 1 < len(lines) \
                and TITLE_RE.match(lines[i + 1][1]):
            r, m = SUBSECTION2_RE, SUBSECTION2_RE.match(f"{line.strip()} {lines[i + 1][1].strip()}")
        cur_clause = (cur or {}).get("clause") or ""
        if m and r is SECTION_RE and cur_clause and (
                cur_clause == m.group(1) or cur_clause.startswith(m.group(1) + ".")):
            continue                    # 每頁頁首重複的「CHAPTER 8 – …」，不是新的一章
        if m and r is SUBSECTION2_RE and cur_clause.split(".")[0] != m.group(1).split(".")[0]:
            m = None                    # 章號對不上，當成一般內文
        if m:
            if cur:
                blocks.append(cur)
            cur = {"clause": m.group(1), "heading": (m.group(2) or "").strip() or None,
                   "lines": [(page, line)]}
        else:
            if cur is None:
                cur = {"clause": None, "heading": None, "lines": []}
            cur["lines"].append((page, line))
    if cur:
        blocks.append(cur)
    return _make_chunks(doc_id, blocks)


def clause_chunker(doc_id: str, pages: list[Page]) -> list[Chunk]:
    return _split_by([CLAUSE_RE, ZH_CHAPTER_RE], doc_id, pages)


def section_chunker(doc_id: str, pages: list[Page]) -> list[Chunk]:
    return _split_by([SECTION_RE, SUBSECTION_RE, SUBSECTION2_RE], doc_id, pages)


def fixed_chunker(doc_id: str, pages: list[Page]) -> list[Chunk]:
    """固定長度、不看條號（對照組）。重疊靠下一段從前一段尾巴的 overlap 字開始。"""
    cfg = settings()["chunking"]
    size, overlap = cfg["fixed_size"], cfg["fixed_overlap"]
    blocks = []
    for p in pages:
        t = p.text
        for i in range(0, max(len(t), 1), size - overlap):
            blocks.append({"clause": None, "heading": None, "lines": [(p.page, t[i : i + size])]})
    return _make_chunks(doc_id, blocks)


CHUNKERS = {"clause": clause_chunker, "section": section_chunker, "fixed": fixed_chunker}


def chunk_document(doc_id: str, pages: list[Page], method: str | None = None) -> list[Chunk]:
    method = method or doc_meta(doc_id)["chunker"]
    return CHUNKERS[method](doc_id, pages)
