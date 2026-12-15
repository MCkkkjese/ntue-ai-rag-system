"""跑測試題，計算：檢索命中率、拒答正確率、引用通過率。

    python scripts/evaluate.py                 # 全部題目
    python scripts/evaluate.py --type 查某一條  # 只跑某一類
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from biosafety_rag.generation.llm import PROVIDERS, LLMConfig, default_config  # noqa: E402
from biosafety_rag.pipeline import answer  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--type", default=None)
    ap.add_argument("--provider", choices=list(PROVIDERS), default=None)
    ap.add_argument("--model", default=None)
    args = ap.parse_args()
    base = default_config()
    llm = LLMConfig(provider=args.provider or base.provider,
                    model=args.model if (args.model or args.provider) else base.model)

    qs = yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))["questions"]
    qs = [q for q in qs if q.get("question") and (not args.type or q["type"] == args.type)]

    results = []
    for q in qs:
        a = answer(q["question"], llm=llm)
        got = {(h.chunk.doc_id, h.chunk.clause) for h in a.evidence}
        expect = {(e["doc_id"], e.get("clause")) for e in q.get("expected", [])}
        hit = bool(expect & got) if expect else None
        results.append({
            "id": q["id"], "type": q["type"], "question": q["question"],
            "should_refuse": q.get("should_refuse", False), "refused": a.refused,
            "reason": a.reason, "retrieval_hit": hit, "answer": a.text,
            "model": f"{llm.provider}/{llm.model}",
        })
        print(f"[{q['id']}] {'拒答' if a.refused else '回答'}  命中={hit}  {q['question']}")

    refuse_ok = sum(r["refused"] == r["should_refuse"] for r in results)
    hits = [r["retrieval_hit"] for r in results if r["retrieval_hit"] is not None]
    print(f"\n拒答判斷正確：{refuse_ok}/{len(results)}")
    if hits:
        print(f"檢索命中率：{sum(hits)}/{len(hits)}")

    out = ROOT / "eval" / "results" / f"run_{time.strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"結果已存到 {out}")


if __name__ == "__main__":
    main()
