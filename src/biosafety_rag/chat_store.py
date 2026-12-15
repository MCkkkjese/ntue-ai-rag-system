"""網頁的對話紀錄，兩種存法：

- FileStore：存成 data/chats/<id>.json，給自己電腦上用（已列在 .gitignore）。
- BrowserStore：公開上架時用。紀錄只存在「每個訪客自己的瀏覽器」（localStorage），
  伺服器不留任何人的對話；app.py 用一個小元件把資料在瀏覽器和這裡之間同步。
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, is_dataclass

from .config import ROOT
from .models import Answer, Chunk, Citation, Hit

CHAT_DIR = ROOT / "data" / "chats"
MAX_BROWSER_CHATS = 30       # 瀏覽器空間有限（約 5MB），只留最近 30 段
SLIM_TEXT = 400              # 存到瀏覽器時，每段原文只留網頁會顯示的前 400 字


def new_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]


def _encode(m: dict, slim: bool = False) -> dict:
    m = dict(m)
    # 網頁熱重載後 Answer 類別會是新的一份，isinstance 會失敗，所以只看是不是 dataclass
    if is_dataclass(m.get("answer")):
        a = asdict(m["answer"])
        if slim:
            for h in a["evidence"]:
                h["chunk"]["text"] = h["chunk"]["text"][:SLIM_TEXT]
        m["answer"] = a
    return m


def _decode(m: dict) -> dict:
    a = m.get("answer")
    if isinstance(a, dict):
        a = dict(a)
        a["citations"] = [Citation(**c) for c in a.get("citations", [])]
        a["evidence"] = [Hit(chunk=Chunk(**h["chunk"]), score=h["score"], sources=h.get("sources", []))
                         for h in a.get("evidence", [])]
        m = dict(m, answer=Answer(**a))
    return m


def _record(chat_id: str, messages: list[dict], slim: bool) -> dict:
    title = next((m["content"] for m in messages if m["role"] == "user"), "新對話")
    return {"id": chat_id, "title": title[:40], "updated": time.time(),
            "messages": [_encode(m, slim) for m in messages]}


class FileStore:
    def save(self, chat_id: str, messages: list[dict]) -> None:
        if not messages:
            return
        CHAT_DIR.mkdir(parents=True, exist_ok=True)
        data = _record(chat_id, messages, slim=False)
        (CHAT_DIR / f"{chat_id}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def load(self, chat_id: str) -> list[dict]:
        f = CHAT_DIR / f"{chat_id}.json"
        if not f.exists():
            return []
        return [_decode(m) for m in json.loads(f.read_text(encoding="utf-8"))["messages"]]

    def list_chats(self) -> list[dict]:
        """[{id, title, updated}]，最新的在前面。"""
        out = []
        for f in CHAT_DIR.glob("*.json") if CHAT_DIR.exists() else []:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                out.append({"id": d["id"], "title": d["title"], "updated": d["updated"]})
            except (json.JSONDecodeError, KeyError):
                continue
        return sorted(out, key=lambda d: d["updated"], reverse=True)

    def delete(self, chat_id: str) -> None:
        (CHAT_DIR / f"{chat_id}.json").unlink(missing_ok=True)


class BrowserStore:
    """資料放在記憶體，由 app.py 同步到訪客瀏覽器的 localStorage。"""

    def __init__(self) -> None:
        self.chats: dict[str, dict] = {}
        self.loaded = False          # 瀏覽器裡的舊紀錄讀進來了沒

    def load_json(self, text: str | None) -> None:
        try:
            data = json.loads(text or "{}")
            self.chats = data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            self.chats = {}
        self.loaded = True

    def dump(self) -> str:
        return json.dumps(self.chats, ensure_ascii=False)

    def save(self, chat_id: str, messages: list[dict]) -> None:
        if not messages:
            return
        self.chats[chat_id] = _record(chat_id, messages, slim=True)
        for old in [c["id"] for c in self.list_chats()][MAX_BROWSER_CHATS:]:
            self.chats.pop(old, None)

    def load(self, chat_id: str) -> list[dict]:
        rec = self.chats.get(chat_id)
        return [_decode(m) for m in rec["messages"]] if rec else []

    def list_chats(self) -> list[dict]:
        out = [{"id": c["id"], "title": c["title"], "updated": c["updated"]} for c in self.chats.values()]
        return sorted(out, key=lambda d: d["updated"], reverse=True)

    def delete(self, chat_id: str) -> None:
        self.chats.pop(chat_id, None)
