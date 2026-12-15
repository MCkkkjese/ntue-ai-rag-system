"""呼叫 LLM 的地方，支援多家供應商：Anthropic（Claude）、Google（Gemini）、OpenAI（GPT）。

每家用自己的官方 SDK；錯誤統一轉成下面幾種，網頁介面才能顯示好懂的訊息。
使用者在網頁選供應商、模型、填金鑰 → 包成 LLMConfig 一路傳下去；
命令列沒給就用 settings.yaml 的預設值，金鑰從 .env／環境變數讀。
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from ..config import ROOT, settings

PROVIDERS = {
    "anthropic": {"label": "Anthropic（Claude）", "env": "ANTHROPIC_API_KEY",
                  "key_url": "https://console.anthropic.com/settings/keys", "key_hint": "sk-ant-…"},
    "google": {"label": "Google（Gemini）", "env": "GEMINI_API_KEY",
               "key_url": "https://aistudio.google.com/apikey", "key_hint": "AIza…"},
    "openai": {"label": "OpenAI（GPT）", "env": "OPENAI_API_KEY",
               "key_url": "https://platform.openai.com/api-keys", "key_hint": "sk-…"},
}

# 支援 server-side fallback 與 effort 參數的 Claude 模型（其他 Claude 模型就送最基本的請求）
_CLAUDE_FALLBACK = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}


# ── 統一的錯誤類型 ────────────────────────────────────
class LLMError(RuntimeError):
    """其他 API 錯誤。"""


class LLMAuthError(LLMError):
    """金鑰無效或沒有權限。"""


class LLMRateLimitError(LLMError):
    """請求太頻繁或額度不足。"""


class LLMConnectionError(LLMError):
    """連不上供應商。"""


class ModelRefusal(LLMError):
    """模型的安全機制拒絕回答。"""


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "anthropic"
    model: str | None = None      # None → 用 settings.yaml 的預設模型
    api_key: str | None = None    # None → 讀 .env／環境變數


def default_config() -> LLMConfig:
    """預設供應商／模型：網頁勾「記住金鑰」時存在 .env 的優先，其次是 settings.yaml。"""
    import os

    _load_env()
    g = settings()["generation"]
    provider = os.environ.get("RAG_PROVIDER") or g["provider"]
    if provider not in PROVIDERS:
        provider = g["provider"]
    model = os.environ.get(f"RAG_MODEL_{provider.upper()}") or g["models"][provider]
    return LLMConfig(provider=provider, model=model)


def _load_env() -> None:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")


# ── 各家實作 ──────────────────────────────────────────
@lru_cache(maxsize=16)
def _client(provider: str, api_key: str | None):
    _load_env()
    if provider == "anthropic":
        import anthropic

        return anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
    if provider == "google":
        from google import genai

        return genai.Client(api_key=api_key) if api_key else genai.Client()  # 讀 GEMINI_API_KEY／GOOGLE_API_KEY
    if provider == "openai":
        from openai import OpenAI

        return OpenAI(api_key=api_key) if api_key else OpenAI()
    raise ValueError(f"不支援的供應商：{provider}")


def _ask_anthropic(client, model, prompt, system, max_tokens, effort) -> str:
    kwargs = {"system": system} if system else {}
    if model in _CLAUDE_FALLBACK:
        # 生物安全題材可能觸發安全分類器；被拒時 API 自動改用備援模型重跑
        resp = client.beta.messages.create(
            model=model, max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": effort},
            messages=[{"role": "user", "content": prompt}], **kwargs,
        )
    else:
        resp = client.messages.create(
            model=model, max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}], **kwargs,
        )
    if resp.stop_reason == "refusal":
        raise ModelRefusal(str(getattr(resp, "stop_details", "")))
    return "".join(b.text for b in resp.content if b.type == "text")


def _ask_google(client, model, prompt, system, max_tokens, effort) -> str:
    from google.genai import types

    # 不設輸出上限：Gemini 的「思考」也算在上限內，設太小會只思考沒回答
    resp = client.models.generate_content(
        model=model, contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system) if system else None,
    )
    if resp.text is None:
        feedback = getattr(resp, "prompt_feedback", None)
        reason = getattr(resp.candidates[0], "finish_reason", None) if resp.candidates else None
        raise ModelRefusal(f"Gemini 沒有回傳內容（{feedback or reason}）")
    return resp.text


def _ask_openai(client, model, prompt, system, max_tokens, effort) -> str:
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    # 不設輸出上限：推理模型的思考也算在上限內
    resp = client.chat.completions.create(model=model, messages=messages)
    msg = resp.choices[0].message
    if getattr(msg, "refusal", None):
        raise ModelRefusal(msg.refusal)
    return msg.content or ""


_ASK = {"anthropic": _ask_anthropic, "google": _ask_google, "openai": _ask_openai}


def _translate_error(provider: str, e: Exception) -> Exception | None:
    """把各家 SDK 的例外轉成統一的錯誤類型；認不得就回 None（原樣丟出）。"""
    if provider in ("anthropic", "openai"):
        sdk = __import__(provider)
        if isinstance(e, (sdk.AuthenticationError, sdk.PermissionDeniedError)):
            return LLMAuthError(str(e))
        if isinstance(e, sdk.RateLimitError):
            return LLMRateLimitError(str(e))
        if isinstance(e, sdk.APIConnectionError):
            return LLMConnectionError(str(e))
        if isinstance(e, sdk.APIStatusError):
            return LLMError(f"{e.status_code}：{e.message}")
    if provider == "google":
        from google.genai import errors

        if isinstance(e, errors.APIError):
            text = f"{e.status or ''} {e.message or ''}"
            if e.code in (401, 403) or "API_KEY" in text or "API key" in text:
                return LLMAuthError(text)
            if e.code == 429:
                return LLMRateLimitError(text)
            return LLMError(f"{e.code}：{text}")
    # 三家 SDK 在「完全沒給金鑰」時，建立 client 就會丟出訊息含 api key／authentication 的例外
    msg = str(e).lower()
    if any(k in msg for k in ("api_key", "api key", "authentication method")):
        return LLMAuthError("沒有設定 API 金鑰")
    import httpx

    if isinstance(e, httpx.TransportError):
        return LLMConnectionError(str(e))
    return None


def ask_text(prompt: str, system: str | None = None, max_tokens: int | None = None,
             effort: str | None = None, llm: LLMConfig | None = None) -> str:
    g = settings()["generation"]
    llm = llm or default_config()
    model = llm.model or g["models"][llm.provider]
    try:
        client = _client(llm.provider, llm.api_key)
        return _ASK[llm.provider](client, model, prompt, system,
                                  max_tokens or g["max_tokens"], effort or g["effort"])
    except LLMError:
        raise
    except Exception as e:
        mapped = _translate_error(llm.provider, e)
        if mapped is None:
            raise
        raise mapped from e


# ── 模型清單（網頁的下拉選單用）──────────────────────
_SKIP = ("embed", "tts", "audio", "image", "imagen", "veo", "realtime", "transcribe",
         "search", "moderation", "whisper", "dall-e", "davinci", "babbage", "live", "aqa", "learnlm")


def list_models(provider: str, api_key: str | None) -> list[str]:
    """向供應商查這把金鑰能用的聊天模型，新的排前面。金鑰無效會丟 LLMAuthError。"""
    try:
        client = _client(provider, api_key)
        if provider == "anthropic":
            names = [m.id for m in client.models.list()]
        elif provider == "google":
            names = [m.name.removeprefix("models/") for m in client.models.list()
                     if "generateContent" in (m.supported_actions or []) and "gemini" in m.name]
        else:
            names = [m.id for m in client.models.list()
                     if m.id.startswith(("gpt-", "o1", "o3", "o4", "o5", "chatgpt"))]
    except LLMError:
        raise
    except Exception as e:
        mapped = _translate_error(provider, e)
        if mapped is None:
            raise
        raise mapped from e
    names = [n for n in names if not any(s in n.lower() for s in _SKIP)]
    if provider == "anthropic":
        return names  # API 本身就是新的在前
    return sorted(set(names), reverse=True)
