"""把標準 RAG 的七個步驟串起來（原文層）。

1 切塊 → 2 建索引（離線，scripts/ingest.py、scripts/build_index.py）
3 檢索 → 4 重排序 → 5 生成 → 6 引用檢查 → 7 拒答（線上，本檔）
"""
from __future__ import annotations

from .config import settings
from .generation.generator import generate
from .generation.llm import ModelRefusal
from .models import Answer
from .retrieval.hybrid import retrieve
from .retrieval.reranker import rerank
from .router import mentioned_docs
from .verify.citation_check import check_all
from .verify.refusal import citations_failed, too_irrelevant


def answer(question: str, api_key: str | None = None) -> Answer:
    """api_key 不給就用 .env／環境變數裡的金鑰。"""
    refusal_text = settings()["refusal"]["refusal_text"]

    # 3. 檢索（有指名文件就只搜那幾份）
    candidates = retrieve(question, doc_ids=mentioned_docs(question), api_key=api_key)
    # 4. 重排序，留前 5 段
    top = rerank(question, candidates)

    # 7a. 相關程度太低 → 直接拒答，不呼叫 LLM
    if too_irrelevant(top):
        return Answer(question, refusal_text, [], top, refused=True, reason="low_relevance")

    # 5. 生成
    try:
        text, cites = generate(question, top, api_key)
    except ModelRefusal as e:
        return Answer(question, refusal_text, [], top, refused=True, reason=f"model_refusal: {e}")

    if text == refusal_text:
        return Answer(question, refusal_text, [], top, refused=True, reason="model_said_no_evidence")

    # 6. 引用檢查
    results = check_all(cites, top)
    # 7b. 引用檢查沒過 → 拒答
    if citations_failed(text, results):
        problems = "; ".join(r.problem for r in results if not r.ok) or "沒有引用"
        return Answer(question, refusal_text, cites, top, refused=True, reason=f"citation_failed: {problems}")

    return Answer(question, text, cites, top)
