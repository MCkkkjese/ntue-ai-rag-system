"""步驟 2：建索引（向量資料庫＋BM25），並建立結構化層的資料表。

    python scripts/build_index.py                     # 全部重建（向量約 17 分鐘）
    python scripts/build_index.py --annotated-only    # 切法沒變、只加了適用等級／圖提示時，只更新那些段落的向量
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.index import keyword_index, vector_store  # noqa: E402
from biosafety_rag.ingest import load_chunks  # noqa: E402
from biosafety_rag.structured.db import init_db  # noqa: E402
from biosafety_rag.structured.extract import load_requirements  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotated-only", action="store_true")
    args = ap.parse_args()
    chunks = load_chunks()
    print(f"共 {len(chunks):,} 個 chunk")
    print("建立 BM25 關鍵字索引 ...")
    keyword_index.build(chunks)
    print("建立向量索引（第一次會下載 embedding 模型）...")
    targets = [c for c in chunks if c.applies] if args.annotated_only else chunks
    print(f"  更新 {len(targets):,} 段的向量")
    vector_store.build(targets)
    if not args.annotated_only:
        print(f"  刪除 {vector_store.remove_stale({c.chunk_id for c in chunks}):,} 段過時的向量")
    print("建立結構化層資料表 ...")
    init_db()
    print(f"寫入 {load_requirements():,} 條要求")


if __name__ == "__main__":
    main()
