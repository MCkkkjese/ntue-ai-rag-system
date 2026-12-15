"""跑測試題（eval/questions.yaml），算分數。

兩種模式：

    python scripts/evaluate.py                        # 只測檢索（預設）：不呼叫 LLM、不花 API 額度
    python scripts/evaluate.py --full --provider google --model gemini-3.5-flash-lite
                                                      # 完整流程：會呼叫 LLM（每題約 2 次）
    python scripts/evaluate.py --ids raw-clause-1 st-listall-1   # 只跑指定題目
    python scripts/evaluate.py --type 全部列出來                    # 只跑某一類

分數說明：
    候選召回   混合檢索撈到的候選（約 30～60 段）裡，有幾成標準條文 → 看「檢索」有沒有找到
    前5召回    交給 LLM 的證據段落裡，有幾成標準條文 → 看「真正交給 LLM 的」夠不夠
               （步驟 1、2 時證據固定是前 5 段；步驟 5 起依題型分流，可能加上資料庫與對應條文）
    前5命中    證據至少有一條標準條文
    拒答正確   該拒答的有拒答、不該拒答的沒拒答
    重點覆蓋   （完整模式）回答涵蓋 must_include 重點的比例
    引用命中   （完整模式）引用的條文至少一條是標準條文
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from biosafety_rag.generation.llm import PROVIDERS, LLMConfig, default_config  # noqa: E402


def clause_match(expected: str, got: str | None) -> bool:
    """標準答案寫 "8" 時，"8"、"8.3" 都算對；寫 "3.2.15" 就要完全一樣。"""
    return bool(got) and (got == expected or got.startswith(expected + "."))


def recall(expected: list[dict], chunks) -> float | None:
    if not expected:
        return None
    found = sum(
        any(c.doc_id == e["doc_id"] and clause_match(str(e["clause"]), c.clause) for c in chunks)
        for e in expected
    )
    return found / len(expected)


def coverage(patterns: list[str], text: str) -> float | None:
    if not patterns:
        return None
    return sum(bool(re.search(p, text, re.I)) for p in patterns) / len(patterns)


def pct(xs: list[float]) -> str:
    return f"{sum(xs) / len(xs) * 100:5.1f}%" if xs else "   - "


def run_retrieval_only(q: dict) -> dict:
    """走跟正式回答一樣的分流與檢索（含資料庫、文件關係），只是不呼叫 LLM。"""
    from biosafety_rag.pipeline import gather_evidence
    from biosafety_rag.retrieval.hybrid import retrieve
    from biosafety_rag.router import mentioned_docs
    from biosafety_rag.verify.refusal import too_irrelevant

    queries = [q["question"]] + ([q["en"]] if q.get("en") else [])
    cands = retrieve(q["question"], doc_ids=mentioned_docs(q["question"]), queries=queries)
    evidence, _, layer, flow = gather_evidence(q["question"], queries=queries)
    best = sorted(evidence, key=lambda h: h.score, reverse=True)
    return {
        "refused": too_irrelevant(best),
        "layer": layer,
        "flow": flow,
        "cand_recall": recall(q.get("expected", []), [h.chunk for h in cands]),
        "top_recall": recall(q.get("expected", []), [h.chunk for h in evidence]),
        "n_evidence": len(evidence),
        "top": [f"{h.chunk.doc_id} {h.chunk.clause} p{h.chunk.page_start} ({h.score:.2f}) {','.join(h.sources)}"
                for h in evidence],
    }


def run_full(q: dict, llm: LLMConfig) -> dict:
    from biosafety_rag.pipeline import answer

    a = answer(q["question"], llm=llm)
    cited = " ".join(f"{c.doc_id} {c.clause}" for c in a.citations)
    expected = q.get("expected", [])
    cite_hit = None
    if expected and not a.refused:
        cite_hit = any(c.doc_id == e["doc_id"] and clause_match(str(e["clause"]), c.clause)
                       for c in a.citations for e in expected)
    return {
        "refused": a.refused,
        "reason": a.reason,
        "layer": a.layer,
        "flow": a.notes,
        "n_evidence": len(a.evidence),
        "top_recall": recall(expected, [h.chunk for h in a.evidence]),
        "coverage": None if a.refused else coverage(q.get("must_include", []), a.text + " " + cited),
        "cite_hit": cite_hit,
        "answer": a.text,
        "citations": [f"{c.doc_id} {c.clause} p{c.page}" for c in a.citations],
        "top": [f"{h.chunk.doc_id} {h.chunk.clause} p{h.chunk.page_start} ({h.score:.2f})" for h in a.evidence],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="跑完整流程（會呼叫 LLM）")
    ap.add_argument("--type", default=None)
    ap.add_argument("--ids", nargs="*", default=None)
    ap.add_argument("--provider", choices=list(PROVIDERS), default=None)
    ap.add_argument("--model", default=None)
    ap.add_argument("--label", default="", help="這次跑的名稱，例如「步驟2 表格」，會寫進結果檔")
    args = ap.parse_args()

    qs = yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))["questions"]
    qs = [q for q in qs
          if (not args.type or q["type"] == args.type) and (not args.ids or q["id"] in args.ids)]

    llm = None
    if args.full:
        base = default_config()
        llm = LLMConfig(provider=args.provider or base.provider,
                        model=args.model if (args.model or args.provider) else base.model)
        print(f"完整模式：{llm.provider}/{llm.model or '預設模型'}，共 {len(qs)} 題\n")
    else:
        print(f"只測檢索模式（不呼叫 LLM），共 {len(qs)} 題\n")

    results = []
    for q in qs:
        r = run_full(q, llm) if args.full else run_retrieval_only(q)
        r.update(id=q["id"], type=q["type"], question=q["question"],
                 should_refuse=q.get("should_refuse", False))
        r["refuse_ok"] = r["refused"] == r["should_refuse"]
        results.append(r)
        bits = [f"拒答{'✓' if r['refuse_ok'] else '✗'}"]
        if r.get("cand_recall") is not None:
            bits.append(f"候選召回 {r['cand_recall']:.0%}")
        if r.get("top_recall") is not None:
            bits.append(f"前5召回 {r['top_recall']:.0%}")
        if r.get("coverage") is not None:
            bits.append(f"重點 {r['coverage']:.0%}")
        if r.get("cite_hit") is not None:
            bits.append(f"引用{'✓' if r['cite_hit'] else '✗'}")
        bits.append(f"[{ {'raw': '原文', 'structured': '結構', 'synthesis': '綜合'}.get(r.get('layer'), '?') }層 {r.get('n_evidence', '?')}段]")
        print(f"[{q['id']:<15}] " + "  ".join(bits))

    # ── 總結：整體 + 各題型 ──
    def summary(rs: list[dict]) -> dict:
        col = lambda k: [float(r[k]) for r in rs if r.get(k) is not None]  # noqa: E731
        return {
            "題數": len(rs),
            "候選召回": pct(col("cand_recall")),
            "前5召回": pct(col("top_recall")),
            "前5命中": pct([float(x > 0) for x in col("top_recall")]),
            "拒答正確": pct(col("refuse_ok")),
            "重點覆蓋": pct(col("coverage")),
            "引用命中": pct(col("cite_hit")),
        }

    by_type = defaultdict(list)
    for r in results:
        by_type[r["type"]].append(r)
    table = {"全部": summary(results)} | {t: summary(rs) for t, rs in by_type.items()}
    keys = ["題數", "候選召回", "前5召回", "前5命中", "拒答正確"] + (["重點覆蓋", "引用命中"] if args.full else [])
    print("\n" + f"{'題型':<10}" + "".join(f"{k:>8}" for k in keys))
    for name, s in table.items():
        print(f"{name:<10}" + "".join(f"{str(s[k]):>9}" for k in keys))

    out = ROOT / "eval" / "results" / f"run_{time.strftime('%Y%m%d_%H%M%S')}{'_full' if args.full else ''}.json"
    out.write_text(json.dumps({
        "label": args.label, "mode": "full" if args.full else "retrieval_only",
        "model": f"{llm.provider}/{llm.model}" if llm else None,
        "summary": table, "results": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n結果已存到 {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
