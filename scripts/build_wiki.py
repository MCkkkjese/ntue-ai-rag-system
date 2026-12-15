"""綜合層：產生 LLM Wiki 主題頁（產生後要人工審閱，把 reviewed: false 改成 true）。

    python scripts/build_wiki.py            # 產生全部預設主題
    python scripts/build_wiki.py 門禁與前室  # 只產生指定主題
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.synthesis.wiki_builder import TOPICS, build_page  # noqa: E402

for topic in sys.argv[1:] or list(TOPICS):
    print("已產生", build_page(topic), flush=True)
