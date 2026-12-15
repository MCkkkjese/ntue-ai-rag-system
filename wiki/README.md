# 綜合層（LLM Wiki）

由 `scripts/build_wiki.py` 產生的主題頁面，一個主題一個 `.md`。

- 每頁開頭的 `reviewed: false` 代表還沒人工審閱，審過再改成 `true`。
- 頁面內每個論點都要附 `[doc_id 條號 p.頁碼]`，可以回原文層核對。
- 適合回答跨文件、跨階段的整體性問題。
