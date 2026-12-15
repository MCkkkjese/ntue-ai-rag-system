"""步驟 5：生成。把證據段落和問題交給 LLM，要求它只能根據這些段落回答。"""
from __future__ import annotations

import json
import re

from ..models import Citation, Hit
from .llm import LLMConfig, ask_text
from .prompts import SYSTEM, build_prompt


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {"answer": text.strip(), "citations": []}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"answer": text.strip(), "citations": []}


def generate(question: str, hits: list[Hit], llm: LLMConfig | None = None,
             notes: list[str] | None = None) -> tuple[str, list[Citation]]:
    raw = ask_text(build_prompt(question, hits, notes), system=SYSTEM, llm=llm)
    data = _extract_json(raw)
    cites = [
        Citation(
            doc_id=c.get("doc_id", ""),
            clause=c.get("clause") or None,
            page=int(c["page"]) if str(c.get("page", "")).isdigit() else None,
            quote=c.get("quote", ""),
        )
        for c in data.get("citations", [])
    ]
    return data.get("answer", "").strip(), cites
