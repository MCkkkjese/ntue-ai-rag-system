"""跨語言查詢：中文問題補一個英文版本，讓 BM25 也對得到英文文件。"""
from __future__ import annotations

import re

from ..generation.llm import ask_text

_HAS_ZH = re.compile(r"[一-鿿]")


def expand_query(question: str) -> list[str]:
    if not _HAS_ZH.search(question):
        return [question]
    english = ask_text(
        "Translate this biosafety / laboratory-design question into English. "
        "Keep clause numbers, abbreviations (BSL-3, CBS, DRM) and units unchanged. "
        "Reply with the translation only.\n\n" + question,
        max_tokens=300,
        effort="low",
    )
    return [question, english.strip()]
