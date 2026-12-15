"""結構樹＋脈絡文字（白板第 1、2 點，講義紅字「階層式」）。

每段原本只知道自己的條號（例如 3.3.12），不知道上一層是什麼。
這裡把整份文件的條號排成一棵樹：

    第 3 章 實體阻隔要求
      └ 3.3 入口
          └ 3.3.12 前室的阻隔門提供機械式或電子式互鎖裝置…

然後替每一段加一行脈絡（Contextual Retrieval 的做法，但用程式產生、不花 LLM 費用）：

    【出處】實驗室生物安全規範（台灣）＞3 實體阻隔要求＞3.3 入口＞3.3.12

標題從哪來：同一個條號第一次出現時，若有寫在同一行的標題就用它；
若條號單獨一行（台灣規範的表格常見），就用下一行的短句當標題。
"""
from __future__ import annotations

import re

from ..config import doc_meta
from ..models import Chunk

ZH_NUM = {c: i for i, c in enumerate("零一二三四五六七八九十", 0)}
SENTENCE_END = re.compile(r"[。；;:：,，]$")


def _zh_to_int(s: str) -> int | None:
    if s.isdigit():
        return int(s)
    if s == "十":
        return 10
    if s.startswith("十"):
        return 10 + ZH_NUM.get(s[1:], 0)
    if "十" in s:
        a, _, b = s.partition("十")
        return ZH_NUM.get(a, 0) * 10 + (ZH_NUM.get(b, 0) if b else 0)
    return ZH_NUM.get(s)


def _title_from(c: Chunk) -> str | None:
    """取這段的標題：heading，或條號下一行的短句。"""
    if c.heading:
        t = c.heading.strip(" –-:")
    else:
        lines = [x.strip() for x in c.text.splitlines()[1:4] if x.strip()]
        t = lines[0] if lines else ""
    t = re.sub(r"\s+", " ", t)
    if not t or len(t) > 40 or SENTENCE_END.search(t) or t[0] in "■█●•":
        return None
    return t


def build_titles(chunks: list[Chunk]) -> dict[str, str]:
    """{條號: 標題}。只收「上層」編號（章、節），條文本身不需要。"""
    titles: dict[str, str] = {}
    for c in chunks:
        if not c.clause:
            continue
        m = re.match(r"第\s*([一二三四五六七八九十\d]+)\s*章", c.clause)
        key = str(_zh_to_int(m.group(1))) if m else c.clause
        if key and key not in titles:
            t = _title_from(c)
            if t:
                titles[key] = t
    return titles


def context_line(c: Chunk, titles: dict[str, str]) -> str | None:
    if not c.clause:
        return None
    parts = c.clause.split(".")
    path = [doc_meta(c.doc_id)["title"]]
    for i in range(1, len(parts)):
        key = ".".join(parts[:i])
        if key in titles:
            path.append(f"{key} {titles[key]}")
    # 中文條文的第一行是要求本身、不是標題，所以三層以上只在英文文件加標題
    own = titles.get(c.clause) if (len(parts) <= 2 or c.lang == "en") else None
    path.append(f"{c.clause} {own}" if own else c.clause)
    return "【出處】" + "＞".join(path)


def annotate(chunks: list[Chunk]) -> None:
    titles = build_titles(chunks)
    for c in chunks:
        c.context = context_line(c, titles)
