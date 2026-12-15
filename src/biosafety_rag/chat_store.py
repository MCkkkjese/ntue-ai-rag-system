"""網頁的對話紀錄：每段對話存成 data/chats/<id>.json（只存在本機，已列在 .gitignore）。"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, is_dataclass

from .config import ROOT
from .models import Answer, Chunk, Citation, Hit

CHAT_DIR = ROOT / "data" / "chats"


def new_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]


def _encode(m: dict) -> dict:
    m = dict(m)
    # 網頁熱重載後 Answer 類別會是新的一份，isinstance 會失敗，所以只看是不是 dataclass
    if is_dataclass(m.get("answer")):
        m["answer"] = asdict(m["answer"])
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


def save(chat_id: str, messages: list[dict]) -> None:
    if not messages:
        return
    CHAT_DIR.mkdir(parents=True, exist_ok=True)
    title = next((m["content"] for m in messages if m["role"] == "user"), "新對話")
    data = {"id": chat_id, "title": title[:40], "updated": time.time(),
            "messages": [_encode(m) for m in messages]}
    (CHAT_DIR / f"{chat_id}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def load(chat_id: str) -> list[dict]:
    f = CHAT_DIR / f"{chat_id}.json"
    if not f.exists():
        return []
    return [_decode(m) for m in json.loads(f.read_text(encoding="utf-8"))["messages"]]


def list_chats() -> list[dict]:
    """[{id, title, updated}]，最新的在前面。"""
    out = []
    for f in CHAT_DIR.glob("*.json") if CHAT_DIR.exists() else []:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            out.append({"id": d["id"], "title": d["title"], "updated": d["updated"]})
        except (json.JSONDecodeError, KeyError):
            continue
    return sorted(out, key=lambda d: d["updated"], reverse=True)


def delete(chat_id: str) -> None:
    (CHAT_DIR / f"{chat_id}.json").unlink(missing_ok=True)
