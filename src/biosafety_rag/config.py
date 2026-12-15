"""讀取 config/ 底下的設定檔。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"


@lru_cache
def settings() -> dict:
    return yaml.safe_load((CONFIG_DIR / "settings.yaml").read_text(encoding="utf-8"))


@lru_cache
def documents() -> dict:
    return yaml.safe_load((CONFIG_DIR / "documents.yaml").read_text(encoding="utf-8"))


def doc_meta(doc_id: str) -> dict:
    for d in documents()["documents"]:
        if d["id"] == doc_id:
            return d
    raise KeyError(doc_id)


def path(key: str) -> Path:
    """settings.yaml 的 paths.<key>，轉成絕對路徑。"""
    return ROOT / settings()["paths"][key]
