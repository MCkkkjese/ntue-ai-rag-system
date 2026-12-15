"""結構化層的資料庫（SQLite）。

建表、寫入文件清單；requirements / parameters / clause_links 的內容
由 extract.py 從條文整理（可以先人工、之後再用 LLM 抽取＋人工審核）。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ..config import documents, path

SCHEMA = Path(__file__).with_name("schema.sql")


def connect() -> sqlite3.Connection:
    db = path("structured")
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        for d in documents()["documents"]:
            conn.execute(
                "INSERT OR REPLACE INTO documents VALUES (?,?,?,?,?)",
                (d["id"], d["title"], d["lang"], d["authority"], d.get("version")),
            )


def query(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql, params)]
