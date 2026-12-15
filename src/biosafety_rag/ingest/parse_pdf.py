"""步驟 0：PDF → 逐頁文字（data/processed/pages.jsonl）。"""
from __future__ import annotations

import json
from pathlib import Path

import pymupdf

from ..config import ROOT, documents, path
from ..models import Page


def parse_document(doc: dict) -> list[Page]:
    pdf = pymupdf.open(ROOT / doc["file"])
    return [
        Page(doc_id=doc["id"], page=i + 1, text=p.get_text())
        for i, p in enumerate(pdf)
    ]


def parse_all(out: Path | None = None) -> dict[str, list[Page]]:
    out = out or path("processed") / "pages.jsonl"
    result: dict[str, list[Page]] = {}
    with out.open("w", encoding="utf-8") as f:
        for doc in documents()["documents"]:
            pages = parse_document(doc)
            result[doc["id"]] = pages
            for p in pages:
                f.write(json.dumps(p.__dict__, ensure_ascii=False) + "\n")
    return result


def load_pages() -> dict[str, list[Page]]:
    result: dict[str, list[Page]] = {}
    with (path("processed") / "pages.jsonl").open(encoding="utf-8") as f:
        for line in f:
            p = Page(**json.loads(line))
            result.setdefault(p.doc_id, []).append(p)
    return result
