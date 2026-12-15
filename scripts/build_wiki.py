"""綜合層：為指定主題產生 LLM Wiki 頁面（產生後要人工審閱）。

    python scripts/build_wiki.py 門禁 通風與壓差 除汙與廢棄物
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.synthesis.wiki_builder import build_page  # noqa: E402

for topic in sys.argv[1:]:
    print("已產生", build_page(topic))
