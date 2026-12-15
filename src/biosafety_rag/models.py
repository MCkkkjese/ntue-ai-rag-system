"""整個系統共用的資料結構。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Page:
    doc_id: str
    page: int          # 1-indexed，給使用者看的頁碼
    text: str


@dataclass
class Chunk:
    chunk_id: str      # 例如 cbs::3.2.15 或 drm::p300-2
    doc_id: str
    clause: str | None # 條號／章節編號，例如 "3.2.15"；沒有就 None
    heading: str | None
    page_start: int
    page_end: int
    text: str
    lang: str
    authority: str
    applies: str | None = None   # 表格讀出來的適用等級／圖表提示，例如「【適用等級】BSL-4…」

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def search_text(self) -> str:
        """給檢索、重排序、LLM 看的文字：適用等級那行＋原文。
        引用核對仍只比對 text（PDF 上真的有的字）。"""
        return f"{self.applies}\n{self.text}" if self.applies else self.text


@dataclass
class Hit:
    chunk: Chunk
    score: float
    sources: list[str] = field(default_factory=list)  # 哪些檢索器找到它：bm25 / vector


@dataclass
class Citation:
    doc_id: str
    clause: str | None
    page: int | None
    quote: str


@dataclass
class Answer:
    question: str
    text: str
    citations: list[Citation]
    evidence: list[Hit]
    refused: bool = False
    reason: str | None = None   # 拒答原因：low_relevance / citation_failed / model_refusal
