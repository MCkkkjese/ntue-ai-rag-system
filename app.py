"""網頁聊天介面。

    .venv/bin/streamlit run app.py

左側選模型供應商（Anthropic／Google／OpenAI）、填自己的 API 金鑰、挑模型
（勾「記住金鑰」才會存到本機 .env；.env 已列在 .gitignore，不會上傳 GitHub），
中間像一般聊天機器人一樣發問；每個引用都可以展開，看到 PDF 原頁並標出引文。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st
from dotenv import dotenv_values, set_key, unset_key

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from biosafety_rag.config import doc_meta, documents, settings  # noqa: E402
from biosafety_rag.generation.llm import (  # noqa: E402
    PROVIDERS, LLMAuthError, LLMConfig, LLMConnectionError, LLMError, LLMRateLimitError, list_models,
)
from biosafety_rag import chat_store  # noqa: E402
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


LAYER_LABEL = {"raw": "📄 原文層", "structured": "🗂️ 結構化層（資料庫）", "synthesis": "🧭 綜合層（Wiki）"}


def show_answer(a: Answer) -> None:
    st.markdown(a.text)
    if getattr(a, "notes", None):
        st.caption(LAYER_LABEL.get(a.layer, a.layer) + "　｜　" + "；".join(a.notes[1:] or a.notes))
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
                tag = {"db": "　`資料庫`", "link": "　`對應條文`"}.get((h.sources or [""])[0], "")
                st.markdown(
                    f"**{source_label(ch.doc_id, ch.clause, ch.page_start)}** "
                    f"　相關度 {h.score:.2f}{tag}"
                )
                head = "\n".join(x for x in (ch.context, ch.applies) if x)
                if head:
                    st.caption(head)
                st.text(ch.text[:400] + ("…" if len(ch.text) > 400 else ""))


# ── 側邊欄：供應商、金鑰、模型 ─────────────────────────
ENV_FILE = ROOT / ".env"   # 已列在 .gitignore，不會上傳 GitHub


def saved() -> dict:
    return dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}


def remember(name: str, value: str | None) -> None:
    """寫入或刪除 .env 的一個設定；檔案權限設成只有自己能讀。"""
    if value:
        if not ENV_FILE.exists():
            ENV_FILE.touch(mode=0o600)
        if saved().get(name) != value:
            set_key(str(ENV_FILE), name, value, quote_mode="never")
        os.chmod(ENV_FILE, 0o600)
    elif name in saved():
        unset_key(str(ENV_FILE), name, quote_mode="never")


@st.cache_data(show_spinner="驗證金鑰並讀取模型清單…", ttl=3600)
def fetch_models(provider: str, api_key: str) -> list[str]:
    return list_models(provider, api_key)


env = saved()


# ── 使用教學（每次打開網頁會跳出一次）──────────────────────
@st.dialog("📖 使用教學", width="large")
def guide() -> None:
    st.markdown("""
**這是什麼：** 高防護實驗室（BSL-3 等）的法規問答。回答只根據六份文件
（台灣規範／指引、加拿大 CBS／CBH、美國 NIH DRM／Desk Guide），每句都附出處。

**開始使用**
1. 左側 **設定** 選模型供應商（Claude／Gemini／GPT），貼上 API 金鑰，再挑模型。
   勾「在這台電腦記住金鑰」下次就不用再填。
2. 在下方輸入框打問題，或點畫面上的範例問題。

**怎麼看回答**
- 內文的 **[1]、[2]** 是出處；點下面的引用可以看到 **PDF 原頁，引文標成黃色**。
- 回答下方灰字說明這題走了哪一層：📄 原文層、🗂️ 結構化層（資料庫）、🧭 綜合層（Wiki）。
- 「檢索到的原文」可以展開，看系統根據哪些段落回答。
- 找不到依據時會回覆 **「查無依據」** 並說明原因，不會自己編。

**好問的問題**
- 查某一條：「CBS 3.2.15 規定什麼？」
- 查數值：「DRM 規定 BSL-3 每小時至少換氣幾次？」
- 比較：「台灣規範和 CBS 對生物安全櫃的驗證頻率有什麼不同？」
- 全部列出：「列出台灣規範中所有跟正壓防護衣有關的要求」

**其他功能**
- 左側 **＋ 新對話** 開始新的對話；**對話紀錄** 點一下就能回到以前的對話（只存在這台電腦）。
- 左側切到 **📚 Wiki 主題頁** 可以看各主題的跨文件整理。
- 這份教學隨時可以從左側「📖 使用教學」再打開。

> ⚠️ 本系統是課程專題，回答僅供參考；實際作業請以主管機關公告的最新版本為準。
""")
    if st.button("開始使用", type="primary", width="stretch"):
        st.rerun()


if "guide_shown" not in st.session_state:
    st.session_state.guide_shown = True
    guide()

if "chat_id" not in st.session_state:
    st.session_state.chat_id = chat_store.new_id()
    st.session_state.messages = []


def open_chat(chat_id: str | None) -> None:
    """切換到某段對話；None 表示開新對話。"""
    st.session_state.chat_id = chat_id or chat_store.new_id()
    st.session_state.messages = chat_store.load(chat_id) if chat_id else []
    st.session_state.pop("pending", None)


def delete_chat(chat_id: str) -> None:
    chat_store.delete(chat_id)
    if chat_id == st.session_state.chat_id:
        open_chat(None)


with st.sidebar:
    c1, c2 = st.columns([3, 2])
    c1.button("新對話", icon=":material/add:", type="primary", width="stretch", on_click=open_chat, args=(None,))
    if c2.button("教學", icon=":material/menu_book:", width="stretch", help="使用教學"):
        guide()

    chats = chat_store.list_chats()
    with st.expander(f"🕘 對話紀錄（{len(chats)}）", expanded=True):
        if not chats:
            st.caption("還沒有對話紀錄。")
        for ch in chats[:30]:
            here = ch["id"] == st.session_state.chat_id
            a, b = st.columns([5, 1], vertical_alignment="center")
            a.button(("▶ " if here else "") + ch["title"], key=f"open_{ch['id']}", width="stretch",
                     type="secondary", disabled=here, on_click=open_chat, args=(ch["id"],))
            b.button(":material/delete:", key=f"del_{ch['id']}", help="刪除這段對話", type="tertiary",
                     on_click=delete_chat, args=(ch["id"],))

    st.divider()
    st.header("設定")
    providers = list(PROVIDERS)
    provider = st.selectbox(
        "模型供應商",
        options=providers,
        index=providers.index(env["RAG_PROVIDER"]) if env.get("RAG_PROVIDER") in providers else 0,
        format_func=lambda p: PROVIDERS[p]["label"],
        help="用你有金鑰的那一家。檢索部分在本機執行，只有翻譯問題和產生回答會呼叫這家的 API。",
    )
    info = PROVIDERS[provider]
    if f"key_{provider}" not in st.session_state:          # 有記住的金鑰就預先填好
        st.session_state[f"key_{provider}"] = env.get(info["env"]) or ""
    api_key = st.text_input(
        "API 金鑰",
        type="password",
        placeholder=info["key_hint"],
        key=f"key_{provider}",  # 每家的金鑰分開記，切換供應商不會互相覆蓋
        help="沒勾「記住金鑰」時只存在這次瀏覽，重新整理就清掉。",
    ).strip()
    keep = st.checkbox(
        "在這台電腦記住金鑰",
        value=bool(env.get(info["env"])),
        key=f"keep_{provider}",
        help="存到專案資料夾的 .env（只有你的帳號能讀，不會上傳 GitHub）。"
             "命令列的 ask.py、evaluate.py --full 也會用這把金鑰。取消勾選就會刪掉。",
    )
    st.caption(f"還沒有金鑰？到 [{info['key_url'].split('/')[2]}]({info['key_url']}) 申請。")

    model, key_ok = None, False
    if api_key:
        model_var = f"RAG_MODEL_{provider.upper()}"
        default_model = env.get(model_var) or settings()["generation"]["models"][provider]
        try:
            models = fetch_models(provider, api_key)
            key_ok = True
        except LLMAuthError:
            st.error("金鑰無效，或這把金鑰不屬於所選的供應商。")
            models = []
        except LLMError as e:
            st.warning(f"讀不到模型清單（{e}），可以直接輸入模型名稱。")
            models, key_ok = [], True
        if key_ok:
            options = models or [default_model]
            model = st.selectbox(
                "模型",
                options=options,
                index=options.index(default_model) if default_model in options else 0,
                accept_new_options=True,  # 清單裡沒有的也可以自己打
                help="清單是這把金鑰可以使用的模型；也可以直接輸入模型名稱。",
            )

    # 記住／忘記：只有驗證通過的金鑰才存
    if keep and api_key and key_ok:
        remember(info["env"], api_key)
        remember("RAG_PROVIDER", provider)
        if model:
            remember(model_var, model)
        st.caption("✓ 已記住，下次打開會自動填入。")
    elif not keep and env.get(info["env"]):
        remember(info["env"], None)
        remember(f"RAG_MODEL_{provider.upper()}", None)
        st.caption("已從這台電腦刪除這把金鑰。")

    mode = st.radio("頁面", ["💬 問答", "📚 Wiki 主題頁"], horizontal=True, label_visibility="collapsed")

    st.divider()
    st.subheader("知識來源")
    for d in documents()["documents"]:
        st.markdown(f"- {d['title']}　`{d['authority']}`")
    st.caption("回答只根據這六份文件；找不到依據時會回覆「查無依據」。")

ready = bool(api_key and key_ok and model)

# ── Wiki 主題頁（綜合層）────────────────────────────────
if mode.startswith("📚"):
    from biosafety_rag.synthesis.wiki_builder import load_pages

    st.title("📚 Wiki 主題頁")
    st.caption("由 LLM 依六份文件整理的主題頁（綜合層）。標示「尚未審閱」的頁面請對照原文；"
               "回答問題時 Wiki 只當參考筆記，引用一律來自原文。")
    pages = load_pages()
    if not pages:
        st.info("還沒有主題頁。執行 `python scripts/build_wiki.py` 產生。")
        st.stop()
    labels = [f"{p['topic']}　{'✅ 已審閱' if p['reviewed'] else '⚠️ 尚未審閱'}" for p in pages]
    i = st.selectbox("主題", range(len(pages)), format_func=lambda k: labels[k])
    st.markdown(pages[i]["body"])
    st.stop()

# ── 對話區 ───────────────────────────────────────────
st.title("🧪 高防護實驗室法規問答")

answer_fn = load_pipeline()

examples = st.empty()
if not st.session_state.messages:
    with examples.container():
        st.markdown("可以問台灣生物安全規範／指引、加拿大 CBS／CBH、美國 NIH DRM 的內容，每句回答都會附上出處。")
        cols = st.columns(len(EXAMPLES))
        for col, ex in zip(cols, EXAMPLES):
            if col.button(ex, width="stretch", disabled=not ready):
                st.session_state.pending = ex


def show_message(m: dict) -> None:
    if "error" in m:
        st.error(m["error"])
    else:
        show_answer(m["answer"])
    if m.get("model"):
        st.caption(f"由 {m['model']} 回答")


for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "user":
            st.markdown(m["content"])
        else:
            show_message(m)

if not ready:
    st.info("請先在左側選擇模型供應商並輸入 API 金鑰，就可以開始發問。")

typed = st.chat_input("輸入法規問題…", disabled=not ready)
question = typed or st.session_state.pop("pending", None)

if question and ready:
    examples.empty()
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        llm = LLMConfig(provider=provider, model=model, api_key=api_key)
        msg: dict = {"role": "assistant", "model": f"{info['label']} · {model}"}
        try:
            with st.spinner("查詢文件中…"):
                msg["answer"] = answer_fn(question, llm=llm)
        except LLMAuthError:
            msg["error"] = "API 金鑰無效，或沒有使用這個模型的權限。"
        except LLMRateLimitError:
            msg["error"] = "請求太頻繁或額度不足，請稍後再試。"
        except LLMConnectionError:
            msg["error"] = "連不上模型供應商，請檢查網路。"
        except LLMError as e:
            msg["error"] = f"模型呼叫失敗：{e}"
        show_message(msg)
        st.session_state.messages.append(msg)
    chat_store.save(st.session_state.chat_id, st.session_state.messages)
    st.rerun()   # 讓側邊欄的對話紀錄馬上出現這段對話
