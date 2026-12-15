"""命令列問答。

    python scripts/ask.py "BSL-3 實驗室前室的門需要互鎖嗎？"
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.pipeline import answer  # noqa: E402


def main() -> None:
    q = " ".join(sys.argv[1:]) or input("問題：")
    a = answer(q)
    print("\n" + a.text)
    if a.refused:
        print(f"\n（拒答原因：{a.reason}）")
    for c in a.citations:
        print(f"  - [{c.doc_id} {c.clause or ''} p.{c.page}] 「{c.quote}」")
    print("\n檢索到的證據：")
    for h in a.evidence:
        ch = h.chunk
        print(f"  {h.score:.2f}  {ch.doc_id:<10}{ch.clause or '-':<10}p.{ch.page_start}  {ch.text[:50]!r}")


if __name__ == "__main__":
    main()
