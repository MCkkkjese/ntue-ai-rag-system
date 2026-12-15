"""步驟 7：拒答。相關程度太低，或引用檢查沒過，就回覆「查無依據」。"""
from __future__ import annotations

from ..config import settings
from ..models import Hit
from .citation_check import CheckResult


def too_irrelevant(hits: list[Hit]) -> bool:
    return not hits or hits[0].score < settings()["refusal"]["min_rerank_score"]


def citations_failed(answer: str, results: list[CheckResult]) -> bool:
    if answer.strip() == settings()["refusal"]["refusal_text"]:
        return False  # 模型自己說查無依據，不算失敗
    return not results or not all(r.ok for r in results)
