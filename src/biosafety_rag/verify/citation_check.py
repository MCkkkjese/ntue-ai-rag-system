"""步驟 6：引用檢查。

程式逐一核對回答裡引用的文件、條號、頁碼和引述文字，確認真的出現在那 5 段裡。
這一步不靠 LLM，是純字串比對，才能當作最後一道防線。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..models import Citation, Hit


def _norm(s: str) -> str:
    """忽略空白、換行與全半形引號差異。"""
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", "", s).lower()


@dataclass
class CheckResult:
    citation: Citation
    ok: bool
    problem: str | None = None
    matched_chunk_id: str | None = None


def check_citation(cite: Citation, evidence: list[Hit]) -> CheckResult:
    if not cite.quote.strip():
        return CheckResult(cite, False, "沒有引述原文")
    same_doc = [h for h in evidence if h.chunk.doc_id == cite.doc_id]
    if not same_doc:
        return CheckResult(cite, False, f"證據裡沒有文件 {cite.doc_id}")
    q = _norm(cite.quote)
    for h in same_doc:
        c = h.chunk
        if q not in _norm(c.text):
            continue
        if cite.page is not None and not (c.page_start <= cite.page <= c.page_end):
            return CheckResult(cite, False, f"頁碼 {cite.page} 不在 {c.page_start}-{c.page_end}", c.chunk_id)
        # 依章節切的段落（例如 CBH 8.3）裡面還有小節 8.3.1：引用小節號也算對
        if cite.clause and c.clause and _norm(cite.clause) != _norm(c.clause) \
                and not _norm(cite.clause).startswith(_norm(c.clause) + "."):
            return CheckResult(cite, False, f"條號 {cite.clause} 與段落 {c.clause} 不符", c.chunk_id)
        return CheckResult(cite, True, matched_chunk_id=c.chunk_id)
    return CheckResult(cite, False, "引述文字不在任何證據段落中")


def check_all(citations: list[Citation], evidence: list[Hit]) -> list[CheckResult]:
    return [check_citation(c, evidence) for c in citations]
