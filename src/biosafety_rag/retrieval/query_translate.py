"""跨語言查詢：中文問題補一個英文版本，讓 BM25 也對得到英文文件。"""
from __future__ import annotations

import re

from ..generation.llm import LLMAuthError, LLMConfig, ask_text

_HAS_ZH = re.compile(r"[一-鿿]")


def expand_query(question: str, llm: LLMConfig | None = None) -> list[str]:
    if not _HAS_ZH.search(question):
        return [question]
    try:
        english = ask_text(
            "Translate this biosafety / laboratory-design question into English. "
            "Keep clause numbers, abbreviations (BSL-3, CBS, DRM) and units unchanged. "
            "Reply with the translation only.\n\n" + question,
            max_tokens=300,
            effort="low",
            llm=llm,
        )
    except LLMAuthError:
        raise  # 金鑰錯了就直接讓使用者知道
    except Exception as e:  # 連不上、模型拒答等：退回只用原文搜（向量模型本身是多語言）
        print(f"[query_translate] 翻譯失敗，只用原問題檢索：{type(e).__name__}")
        return [question]
    return [question, english.strip()]
