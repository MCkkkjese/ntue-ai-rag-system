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

    def to_dict(self) -> dict:
        return asdict(self)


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
