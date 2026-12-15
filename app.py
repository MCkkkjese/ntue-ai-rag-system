"""網頁聊天介面。

    .venv/bin/streamlit run app.py

左側填自己的 Anthropic API 金鑰（只存在這次瀏覽工作階段，不寫入檔案），
中間像一般聊天機器人一樣發問；每個引用都可以展開，看到 PDF 原頁並標出引文。
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from biosafety_rag.config import doc_meta, documents  # noqa: E402
from biosafety_rag.models import Answer  # noqa: E402

st.set_page_config(page_title="生物安全法規問答", page_icon="🧪")

REASONS = {
    "low_relevance": "知識庫裡找不到和這個問題夠相關的段落。",
    "model_said_no_evidence": "找到的段落不足以回答這個問題。",
    "citation_failed": "回答引用的原文無法在文件中核對到，為了避免給出錯誤答案，系統不提供回答。",
    "model_refusal": "模型拒絕回答這個問題。",
}
EXAMPLES = [
    "BSL-3 前室的阻隔門需要互鎖嗎？",
    "生物安全櫃多久要驗證一次？",
    "CBS 3.2.15 規定什麼？",
]


@st.cache_resource(show_spinner="第一次啟動，正在載入檢索模型（約 30 秒）…")
def load_pipeline():
    """模型只載入一次，之後每次發問都共用。"""
    from biosafety_rag.index.embedder import _model as embedder
    from biosafety_rag.pipeline import answer
    from biosafety_rag.retrieval.hybrid import _chunk_map
    from biosafety_rag.retrieval.reranker import _model as reranker

    embedder()
    reranker()
    _chunk_map()
    return answer


@st.cache_data(show_spinner=False, max_entries=64)
def page_image(doc_id: str, page: int, quote: str) -> tuple[bytes, bool]:
    from biosafety_rag.viewer import render_page

    return render_page(doc_id, page, quote)


def source_label(doc_id: str, clause: str | None, page: int | None) -> str:
    try:
        title = doc_meta(doc_id)["title"]
    except KeyError:
        title = doc_id
    parts = [title]
    if clause:
        parts.append(f"第 {clause} 條")
    if page:
        parts.append(f"PDF 第 {page} 頁")
    return " · ".join(parts)


def show_answer(a: Answer) -> None:
    st.markdown(a.text)
    if a.refused:
        key = (a.reason or "").split(":")[0]
        st.caption(REASONS.get(key, a.reason or ""))

    if a.citations and not a.refused:
        st.markdown("**引用來源**")
        for i, c in enumerate(a.citations, 1):
            with st.expander(f"[{i}] " + source_label(c.doc_id, c.clause, c.page)):
                st.markdown(f"> {c.quote}")
                if c.page:
                    png, found = page_image(c.doc_id, c.page, c.quote)
                    st.image(png, width="stretch")
                    if not found:
                        st.caption("這一頁沒有自動標出引文位置，請對照上方引述文字。")

    if a.evidence:
        with st.expander(f"檢索到的 {len(a.evidence)} 段原文（相關度由高到低）"):
            for h in a.evidence:
                ch = h.chunk
                st.markdown(
                    f"**{source_label(ch.doc_id, ch.clause, ch.page_start)}** "
                    f"　相關度 {h.score:.2f}"
                )
                st.text(ch.text[:400] + ("…" if len(ch.text) > 400 else ""))


# ── 側邊欄 ───────────────────────────────────────────
with st.sidebar:
    st.header("設定")
    api_key = st.text_input(
        "Anthropic API 金鑰",
        type="password",
        placeholder="sk-ant-…",
        help="只存在這次瀏覽工作階段，重新整理頁面就會清掉，不會寫入任何檔案。",
    ).strip()
    st.caption("還沒有金鑰？到 [console.anthropic.com](https://console.anthropic.com) 申請。")

    if st.button("清除對話", width="stretch"):
        st.session_state.messages = []

    st.divider()
    st.subheader("知識來源")
    for d in documents()["documents"]:
        st.markdown(f"- {d['title']}　`{d['authority']}`")
    st.caption("回答只根據這六份文件；找不到依據時會回覆「查無依據」。")

# ── 對話區 ───────────────────────────────────────────
st.title("🧪 高防護實驗室法規問答")

if "messages" not in st.session_state:
    st.session_state.messages = []

answer_fn = load_pipeline()

if not st.session_state.messages:
    st.markdown("可以問台灣生物安全規範／指引、加拿大 CBS／CBH、美國 NIH DRM 的內容，每句回答都會附上出處。")
    cols = st.columns(len(EXAMPLES))
    for col, ex in zip(cols, EXAMPLES):
        if col.button(ex, width="stretch", disabled=not api_key):
            st.session_state.pending = ex

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "user":
            st.markdown(m["content"])
        elif "error" in m:
            st.error(m["error"])
        else:
            show_answer(m["answer"])

if not api_key:
    st.info("請先在左側輸入你的 Anthropic API 金鑰，就可以開始發問。")

typed = st.chat_input("輸入法規問題…", disabled=not api_key)
question = typed or st.session_state.pop("pending", None)

if question and api_key:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        import anthropic

        msg: dict = {"role": "assistant"}
        try:
            with st.spinner("查詢文件中…"):
                msg["answer"] = answer_fn(question, api_key=api_key)
        except anthropic.AuthenticationError:
            msg["error"] = "API 金鑰無效，請確認左側的金鑰是否正確。"
        except anthropic.PermissionDeniedError:
            msg["error"] = "這把金鑰沒有使用此模型的權限。"
        except anthropic.RateLimitError:
            msg["error"] = "請求太頻繁或額度不足，請稍後再試。"
        except anthropic.APIConnectionError:
            msg["error"] = "連不上 Anthropic API，請檢查網路。"
        except anthropic.APIStatusError as e:
            msg["error"] = f"API 錯誤（{e.status_code}）：{e.message}"

        if "error" in msg:
            st.error(msg["error"])
        else:
            show_answer(msg["answer"])
        st.session_state.messages.append(msg)
