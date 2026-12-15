"""綜合層：由 LLM 整理、人可以審閱的主題頁面（LLM Wiki）。

擅長跨文件、跨階段的整體性問題，例如「BSL-3 的門禁要求在各文件裡各怎麼規定」。
每一頁存成 wiki/<主題>.md：
- 頁首（front matter）記錄 keywords（分流時用來找頁面）、reviewed（人工看過才改成 true）
- 內文每個論點都附原文層出處 [doc_id 條號 p.頁碼]

回答問題時，Wiki 頁只當「整理筆記」給 LLM 參考、幫它掌握全貌；
答案的引用仍然必須是原文層的段落（逐字核對），所以 Wiki 寫錯也不會直接變成錯誤引用。
"""
from __future__ import annotations

import re
from collections import defaultdict

from ..config import documents, path
from ..generation.llm import LLMConfig, ask_text
from ..generation.prompts import format_evidence
from ..retrieval.hybrid import retrieve
from ..retrieval.reranker import rerank

# 主題：中文名稱 → (英文檢索句, 分流用關鍵字)
TOPICS = {
    "門禁與前室": ("anteroom doors interlock access control containment barrier entry",
                "門禁 前室 互鎖 阻隔門 進出 入口 anteroom interlock door access"),
    "通風與壓差": ("ventilation air changes directional airflow differential pressure exhaust HEPA",
                "通風 換氣 壓差 氣流 排氣 進氣 HEPA ventilation airflow pressure exhaust"),
    "除汙與廢棄物": ("decontamination waste autoclave effluent treatment validation",
                 "除汙 消毒 滅菌 高壓滅菌器 廢棄物 廢水 汙水 decontamination waste autoclave effluent"),
    "生物安全櫃": ("biological safety cabinet certification installation testing",
               "生物安全櫃 BSC 安全櫃 biological safety cabinet"),
    "人員訓練": ("training program personnel competency records",
             "訓練 教育訓練 人員 能力 training personnel"),
    "緊急應變": ("emergency response plan spill incident failure power",
             "緊急 應變 事故 溢出 意外 失效 停電 emergency incident spill"),
    "性能與查證測試": ("performance verification testing commissioning certification annual",
                  "查證 驗證 測試 確效 性能 試運轉 commissioning verification testing"),
}

WIKI_PROMPT = """根據 <evidence> 為主題「{topic}」寫一頁繁體中文的整理頁面（Markdown，600～1200 字）。
- 先用 3～5 點寫「重點摘要」。
- 再依文件分節（台灣規範、台灣指引、CBS、CBH、DRM、Desk Guide；沒有資料的文件寫「本次檢索未涵蓋」），
  比較各文件的規定，標出效力（強制／採用之標準／指引），有適用等級就寫出來。
- 每個論點後面用 [doc_id 條號 p.頁碼] 標註出處，只能用 evidence 裡有的內容，不可自己補充。
- 最後一節「文件之間的差異與缺口」：列出不一致或沒有規定的地方。
- 不要輸出 JSON，直接輸出 Markdown 內文（不用再寫頁首）。"""


def gather(topic: str, en: str, per_doc: int = 3):
    """每份文件各取最相關的幾段，避免整頁都被 DRM 佔滿。"""
    cands = retrieve(topic, queries=[topic, en])
    ranked = rerank(f"{topic} {en}", cands, top_n=len(cands))
    by_doc = defaultdict(list)
    for h in ranked:
        if len(by_doc[h.chunk.doc_id]) < per_doc and h.score >= 0.05:
            by_doc[h.chunk.doc_id].append(h)
    order = [d["id"] for d in documents()["documents"]]
    return [h for d in order for h in by_doc.get(d, [])]


def build_page(topic: str, llm: LLMConfig | None = None) -> str:
    en, keywords = TOPICS.get(topic, (topic, topic))
    hits = gather(topic, en)
    body = ask_text(format_evidence(hits) + "\n\n" + WIKI_PROMPT.format(topic=topic), llm=llm)
    sources = ", ".join(f"{h.chunk.doc_id} {h.chunk.clause or ''}".strip() for h in hits)
    page = (f"---\ntopic: {topic}\nkeywords: {keywords}\nreviewed: false\n"
            f"sources: {sources}\n---\n\n# {topic}\n\n{body.strip()}\n")
    out = path("wiki") / f"{topic}.md"
    out.write_text(page, encoding="utf-8")
    return str(out)


# ── 查詢：分流到綜合層時，找最相關的一頁 ─────────────────────
def load_pages() -> list[dict]:
    pages = []
    for f in sorted(path("wiki").glob("*.md")):
        if f.name == "README.md":
            continue
        text = f.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        meta = dict(re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M)) if m else {}
        pages.append({"topic": meta.get("topic", f.stem), "keywords": meta.get("keywords", f.stem).split(),
                      "reviewed": meta.get("reviewed") == "true", "body": m.group(2) if m else text,
                      "file": f.name})
    return pages


def find_page(question: str) -> dict | None:
    q = question.lower()
    best, score = None, 0
    for p in load_pages():
        s = sum(k.lower() in q for k in p["keywords"])
        if s > score:
            best, score = p, s
    return best
