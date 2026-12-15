"""步驟 4：補齊結構化層（數值參數、條文對應）。

    python scripts/build_structured.py              # 參數（呼叫 LLM）＋條文對應
    python scripts/build_structured.py --links-only # 只重算條文對應（不花 API）
    python scripts/build_structured.py --reload     # 人工改過 JSON 後，只重新載入資料庫

結果：data/structured/parameters.json、clause_links.json（可人工審核修改），並寫入 biosafety.db。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.generation.llm import PROVIDERS, LLMConfig, default_config  # noqa: E402
from biosafety_rag.structured.db import init_db  # noqa: E402
from biosafety_rag.structured.extract import extract_parameters, load_parameters  # noqa: E402
from biosafety_rag.structured.links import build_links, load_links  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--links-only", action="store_true")
    ap.add_argument("--params-only", action="store_true")
    ap.add_argument("--reload", action="store_true")
    ap.add_argument("--provider", choices=list(PROVIDERS), default=None)
    ap.add_argument("--model", default=None)
    args = ap.parse_args()
    init_db()
    if args.reload:
        print(f"參數 {load_parameters()} 筆、對應 {load_links()} 筆")
        return
    if not args.links_only:
        base = default_config()
        llm = LLMConfig(provider=args.provider or base.provider,
                        model=args.model if (args.model or args.provider) else base.model)
        print(f"用 {llm.provider}/{llm.model} 抽取數值參數 ...")
        print(f"寫入 {extract_parameters(llm)} 個參數")
    if not args.params_only:
        print("建立條文對應 ...")
        print(f"寫入 {build_links()} 筆對應")


if __name__ == "__main__":
    main()
