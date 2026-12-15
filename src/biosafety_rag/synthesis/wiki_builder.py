"""綜合層：由 LLM 整理、人可以審閱的主題頁面（LLM Wiki）。

擅長跨文件、跨階段的整體性問題，例如「BSL-3 的門禁要求在四份文件裡各怎麼規定」。
每一頁存成 wiki/<topic>.md，內文的每個論點都要附原文層的引用，
並在頁首標記 reviewed: false，人工看過才改成 true。
"""
from __future__ import annotations

from ..config import path
from ..generation.llm import LLMConfig, ask_text
from ..generation.prompts import format_evidence
from ..retrieval.hybrid import retrieve
from ..retrieval.reranker import rerank

WIKI_PROMPT = """根據 <evidence> 為主題「{topic}」寫一頁繁體中文的整理頁面（Markdown）。
- 依文件分節，比較各文件的規定，標出效力（強制／採用之標準／指引）。
- 每個論點後面用 [doc_id clause p.頁碼] 標註出處，只能用 evidence 裡有的內容。
- 最後列出「文件之間不一致或沒有規定」的地方。"""


def build_page(topic: str, top_n: int = 15, llm: LLMConfig | None = None) -> str:
    hits = rerank(topic, retrieve(topic, llm=llm), top_n=top_n)
    body = ask_text(format_evidence(hits) + "\n\n" + WIKI_PROMPT.format(topic=topic), llm=llm)
    page = f"---\ntopic: {topic}\nreviewed: false\n---\n\n{body}\n"
    out = path("wiki") / f"{topic}.md"
    out.write_text(page, encoding="utf-8")
    return str(out)
