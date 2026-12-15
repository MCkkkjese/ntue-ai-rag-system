"""步驟 0～1：解析 PDF、切塊，並印出講義那張統計表。

    python scripts/ingest.py            # 依 documents.yaml 的 chunker
    python scripts/ingest.py --method fixed   # 全部改用固定長度（對照組）
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.config import documents, path  # noqa: E402
from biosafety_rag.ingest.chunkers import chunk_document  # noqa: E402
from biosafety_rag.ingest.parse_pdf import parse_all  # noqa: E402
from biosafety_rag.ingest import context  # noqa: E402
from biosafety_rag.ingest.table_marks import annotate  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=["clause", "section", "fixed"], default=None)
    args = ap.parse_args()

    print("解析 PDF ...")
    pages = parse_all()

    out = path("processed") / "chunks.jsonl"
    rows, total_n, total_chars = [], 0, 0
    with out.open("w", encoding="utf-8") as f:
        for doc in documents()["documents"]:
            chunks = chunk_document(doc["id"], pages[doc["id"]], args.method)
            annotate(chunks)   # 表格的適用等級、圖的提示（白板第 7 點）
            context.annotate(chunks)   # 結構樹路徑（白板第 1、2 點）
            for c in chunks:
                f.write(json.dumps(c.to_dict(), ensure_ascii=False) + "\n")
            lens = [len(c.text) for c in chunks]
            n, chars = len(chunks), sum(lens)
            total_n += n
            total_chars += chars
            rows.append((doc["title"], doc["lang"], doc["authority"], n, chars,
                         statistics.median(lens) if lens else 0))

    print(f"\n{'文件':<44}{'語言':<5}{'效力':<8}{'chunk數':>8}{'總字元數':>12}{'中位數':>9}")
    for t, lang, auth, n, chars, med in rows:
        print(f"{t:<44}{lang:<5}{auth:<8}{n:>8,}{chars:>12,}{med:>9,.1f}")
    print(f"{'合計':<57}{total_n:>8,}{total_chars:>12,}")
    print(f"\n已寫入 {out}")


if __name__ == "__main__":
    main()
