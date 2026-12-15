"""生成用的提示詞。"""
from __future__ import annotations

from ..config import doc_meta
from ..models import Hit

SYSTEM = """你是高防護實驗室（BSL-3 等）法規問答助理，使用者是實驗室人員。
規則：
1. 只能根據 <evidence> 裡的段落回答，不能用你自己的知識補充。
2. 每一句結論都要附引用：哪份文件（doc_id）、哪一條（clause）、第幾頁（page），
   以及從該段落「逐字複製」的一小段原文（quote，20～80 字元，不可改寫或翻譯）。
3. 段落完全沒有相關內容時，answer 只寫「查無依據」，citations 留空。寧可不答，也不能答錯。
   比較題、檢核表題只有部分資料時，不要整題拒答：回答段落有寫的部分，並明說哪一部分段落沒有資料。
4. answer 內文每句結論後面用 [1]、[2]… 標註，數字對應 citations 陣列的順序（從 1 開始）。
5. 用繁體中文回答；英文條文的意思可以翻譯，但 quote 必須保留原文。
6. 如果不同文件規定不一致，分別列出並註明各自的效力（強制／採用之標準／指引）。
7. 段落開頭若有「【適用等級】」，那是從 PDF 表格讀出的適用等級，回答時要說清楚這條適用哪些等級、
   不適用哪些等級（例如問 BSL-3，但該條只適用 BSL-4，就要講明）。這行不是原文，quote 不可引用它。
8. 段落開頭若有「【圖】」，表示該頁附有圖、圖的內容沒有完整文字，答案若跟圖有關，請提醒使用者點開原頁看圖。

只輸出一個 JSON 物件，格式：
{"answer": "...", "citations": [{"doc_id": "...", "clause": "...", "page": 12, "quote": "..."}]}"""


def format_evidence(hits: list[Hit]) -> str:
    parts = []
    for i, h in enumerate(hits, 1):
        c = h.chunk
        meta = doc_meta(c.doc_id)
        pages = f"{c.page_start}" if c.page_start == c.page_end else f"{c.page_start}-{c.page_end}"
        parts.append(
            f'<passage n="{i}" doc_id="{c.doc_id}" title="{meta["title"]}" '
            f'authority="{c.authority}" clause="{c.clause or ""}" page="{pages}" source="{",".join(h.sources)}">\n{c.search_text}\n</passage>'
        )
    return "<evidence>\n" + "\n".join(parts) + "\n</evidence>"


def build_prompt(question: str, hits: list[Hit], notes: list[str] | None = None) -> str:
    extra = ""
    if notes:
        extra = "\n\n<notes>（系統補充說明，不是原文，不可引用）\n" + "\n".join(notes) + "\n</notes>"
    return f"{format_evidence(hits)}{extra}\n\n問題：{question}"
