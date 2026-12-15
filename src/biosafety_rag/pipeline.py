"""問答主流程：先分流，再檢索（三層架構）。

1 切塊 → 2 建索引（離線，scripts/ingest.py、scripts/build_index.py）
線上：
  0 分流：判斷題型 → 原文層／結構化層／綜合層（router.py），並看問題有沒有指名文件
  3 檢索：關鍵字＋向量（中文問題另外翻成英文再搜一次）
  4 重排序
     + 結構化層：到資料庫撈出「所有」符合的條文與數值參數，補進證據（前 5 段放不下的題目）
     + 綜合層：找對應的 Wiki 主題頁，當整理筆記給 LLM（不能當引用）
     + 指名兩份以上文件：每份文件至少保留 2 段，比較題才不會只看到一邊
     + 文件關係：證據裡有台灣規範某條，就把對應的 CBS 條文一起帶上（反之亦然；Desk Guide ↔ DRM）
  5 生成 → 6 引用檢查 → 7 拒答
"""
from __future__ import annotations

from .config import settings
from .generation.generator import generate
from .generation.llm import LLMConfig, ModelRefusal
from .models import Answer, Hit
from .retrieval.hybrid import _chunk_map, _heading_only, retrieve
from .retrieval.query_translate import expand_query
from .retrieval.reranker import rerank
from .router import LAYER_STRUCTURED, LAYER_SYNTHESIS, mentioned_docs, route
from .verify.citation_check import check_all
from .verify.refusal import citations_failed, too_irrelevant

TOP_N = {"raw": 5, "structured": 8, "synthesis": 8}
LAYER_NAME = {"raw": "原文層", "structured": "結構化層", "synthesis": "綜合層"}
MAX_DB_ROWS = 12     # 結構化層最多補幾條
MAX_LINKED = 3       # 文件關係最多補幾條


def _chunks_by_clause() -> dict[tuple[str, str], list]:
    """條號 → 段落（內文最長的排第一，避免拿到目錄頁只有標題的那段）。"""
    out: dict[tuple[str, str], list] = {}
    for c in _chunk_map().values():
        if c.clause and not _heading_only(c.text):
            out.setdefault((c.doc_id, c.clause), []).append(c)
    for v in out.values():
        v.sort(key=lambda c: len(c.text), reverse=True)
    return out


def _add(question: str, evidence: list[Hit], chunks: list, source: str) -> int:
    """把資料庫／關係找到的段落補進證據（已在的不重複），並用重排序模型打分數給人看。"""
    have = {h.chunk.chunk_id for h in evidence}
    uniq: list[Hit] = []
    for c in chunks:
        if c.chunk_id not in have:
            have.add(c.chunk_id)
            uniq.append(Hit(chunk=c, score=0.0, sources=[source]))
    if uniq:
        rerank(question, uniq, top_n=len(uniq))   # 只是為了填 score
        evidence.extend(uniq)
    return len(uniq)


def gather_evidence(question: str, llm: LLMConfig | None = None,
                    queries: list[str] | None = None) -> tuple[list[Hit], list[str], str, list[str]]:
    """回傳 (證據段落, 給 LLM 的補充說明, 走哪一層, 給使用者看的流程說明)。"""
    from .structured.links import related
    from .structured.lookup import find_parameters, find_requirements
    from .synthesis.wiki_builder import find_page

    cfg = settings()
    docs = mentioned_docs(question)
    layer = route(question)
    if queries is None:
        queries = expand_query(question, llm) if cfg["retrieval"]["translate_query"] else [question]
    english = queries[1] if len(queries) > 1 else None

    cands = retrieve(question, doc_ids=docs, queries=queries)
    ranked = rerank(question, cands, top_n=len(cands))
    evidence = ranked[: TOP_N[layer]]
    llm_notes: list[str] = []
    flow = [f"分流：{LAYER_NAME[layer]}" + (f"，只搜 {', '.join(docs)}" if docs else "")]

    # 指名兩份以上文件 → 每份至少 2 段
    if docs and len(docs) >= 2:
        for d in docs:
            mine = [h for h in evidence if h.chunk.doc_id == d]
            extra = [h for h in ranked if h.chunk.doc_id == d and h not in evidence][: max(0, 2 - len(mine))]
            evidence.extend(extra)

    by_clause = _chunks_by_clause()
    cmap = _chunk_map()

    # 結構化層：資料庫撈「全部」符合的條文與參數
    if layer == LAYER_STRUCTURED:
        reqs = find_requirements(question, english, docs, limit=MAX_DB_ROWS)
        params = find_parameters(question, english)
        chunks = [cmap[r["chunk_id"]] for r in reqs if r["chunk_id"] in cmap]
        chunks += [cmap[p["chunk_id"]] for p in params if p["chunk_id"] in cmap]
        n = _add(question, evidence, chunks, "db")
        if reqs:
            listing = "、".join(f"{r['doc_id']} {r['clause']}" for r in reqs)
            llm_notes.append(f"資料庫依關鍵字找到 {len(reqs)} 條相關要求：{listing}。"
                             "題目要求「全部／檢核表」時，請逐條檢查這些段落，相關的都要列出。")
        if params:
            llm_notes.append("資料庫中的數值參數：" + "；".join(
                f"{p['doc_id']} {p['clause']} {p['name']} = {p['value']:g}"
                + (f"～{p['value_max']:g}" if p['value_max'] is not None else "") + f" {p['unit'] or ''}"
                for p in params))
        flow.append(f"結構化層：資料庫找到 {len(reqs)} 條要求、{len(params)} 個數值參數，補進 {n} 段")

    # 綜合層：Wiki 主題頁當整理筆記
    if layer == LAYER_SYNTHESIS:
        page = find_page(question)
        if page:
            llm_notes.append(
                f"以下是主題頁「{page['topic']}」（LLM 整理、{'已' if page['reviewed'] else '尚未'}人工審閱），"
                "只能幫你掌握全貌，不能當作引用來源；引用必須來自 evidence 的原文：\n" + page["body"][:3500])
            flow.append(f"綜合層：參考 Wiki 主題頁「{page['topic']}」")

    # 文件關係：帶出對應條文
    linked = []
    for h in list(evidence):
        for d, c, rel in related(h.chunk.doc_id, h.chunk.clause):
            if (not docs or d in docs or rel == "equivalent") and (d, c) in by_clause:
                linked.append(by_clause[(d, c)][0])
    n = _add(question, evidence, linked[:MAX_LINKED], "link")
    if n:
        flow.append(f"文件關係：帶出 {n} 段對應條文")
        llm_notes.append("來源標記為 link 的段落，是依條文對應表帶出的其他文件對應條文，可用來比較。")
    return evidence, llm_notes, layer, flow


def answer(question: str, llm: LLMConfig | None = None) -> Answer:
    """llm 指定供應商／模型／金鑰；不給就用 .env／settings.yaml 的預設。"""
    refusal_text = settings()["refusal"]["refusal_text"]
    evidence, llm_notes, layer, flow = gather_evidence(question, llm)
    best = sorted(evidence, key=lambda h: h.score, reverse=True)

    def refuse(reason, cites=None):
        return Answer(question, refusal_text, cites or [], best, refused=True, reason=reason,
                      layer=layer, notes=flow)

    # 7a. 相關程度太低 → 直接拒答，不呼叫 LLM
    if too_irrelevant(best):
        return refuse("low_relevance")

    # 5. 生成
    try:
        text, cites = generate(question, evidence, llm, notes=llm_notes)
    except ModelRefusal as e:
        return refuse(f"model_refusal: {e}")
    if text == refusal_text:
        return refuse("model_said_no_evidence")

    # 6. 引用檢查 → 7b. 沒過就拒答
    results = check_all(cites, evidence)
    if citations_failed(text, results):
        problems = "; ".join(r.problem for r in results if not r.ok) or "沒有引用"
        return refuse(f"citation_failed: {problems}", cites)
    return Answer(question, text, cites, best, layer=layer, notes=flow)
