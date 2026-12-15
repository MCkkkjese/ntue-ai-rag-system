"""命令列問答。

    python scripts/ask.py "BSL-3 實驗室前室的門需要互鎖嗎？"
    python scripts/ask.py --provider google --model gemini-2.5-flash "生物安全櫃多久驗證一次？"

金鑰從 .env 讀（ANTHROPIC_API_KEY／GEMINI_API_KEY／OPENAI_API_KEY）。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biosafety_rag.generation.llm import PROVIDERS, LLMAuthError, LLMConfig, LLMError, default_config  # noqa: E402
from biosafety_rag.pipeline import answer  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--provider", choices=list(PROVIDERS), default=None)
    ap.add_argument("--model", default=None, help="不給就用 settings.yaml 裡該供應商的預設模型")
    args = ap.parse_args()

    base = default_config()
    llm = LLMConfig(provider=args.provider or base.provider,
                    model=args.model if (args.model or args.provider) else base.model)
    q = " ".join(args.question) or input("問題：")
    try:
        a = answer(q, llm=llm)
    except LLMAuthError:
        sys.exit(f"金鑰無效或沒有設定：請在 .env 填入 {PROVIDERS[llm.provider]['env']}")
    except LLMError as e:
        sys.exit(f"模型呼叫失敗：{e}")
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
