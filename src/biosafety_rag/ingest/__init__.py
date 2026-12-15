"""資料前處理：PDF 解析與切塊。"""
import json

from ..config import path
from ..models import Chunk


def load_chunks() -> list[Chunk]:
    with (path("processed") / "chunks.jsonl").open(encoding="utf-8") as f:
        return [Chunk(**json.loads(line)) for line in f]
