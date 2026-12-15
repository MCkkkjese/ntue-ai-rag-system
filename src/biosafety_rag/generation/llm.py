"""Claude API 的薄包裝。

生物安全題材可能觸發安全分類器（stop_reason == "refusal"），
所以預設開啟 server-side fallback：被拒時 API 會自動改用備援模型重跑。
"""
from __future__ import annotations

from functools import lru_cache

from ..config import settings


class ModelRefusal(RuntimeError):
    pass


@lru_cache(maxsize=8)
def _client(api_key: str | None = None):
    import anthropic
    from dotenv import load_dotenv

    from ..config import ROOT

    load_dotenv(ROOT / ".env")     # 專案根目錄的 .env（不進版控）
    if api_key:
        return anthropic.Anthropic(api_key=api_key)  # 網頁介面使用者填的金鑰
    return anthropic.Anthropic()  # 讀 ANTHROPIC_API_KEY 或 `ant auth login` 的設定


def ask_text(prompt: str, system: str | None = None, max_tokens: int | None = None,
             effort: str | None = None, api_key: str | None = None) -> str:
    cfg = settings()["generation"]
    kwargs = {"system": system} if system else {}
    resp = _client(api_key).beta.messages.create(
        model=cfg["model"],
        max_tokens=max_tokens or cfg["max_tokens"],
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": effort or cfg["effort"]},
        messages=[{"role": "user", "content": prompt}],
        **kwargs,
    )
    if resp.stop_reason == "refusal":
        raise ModelRefusal(str(resp.stop_details))
    return "".join(b.text for b in resp.content if b.type == "text")
