"""Small readers and writers shared by the pipeline stages."""
from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from pathlib import Path

from .paths import PROCESSED

TEXT_BLOCKS = ("VERSE", "PROSE", "PREFACE", "POST_VENBA", "EPILOGUE")


def read_jsonl(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8") as fh:
        for row in fh:
            if row.strip():
                yield json.loads(row)


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def load_lines(blocks: tuple[str, ...] | None = None) -> list[dict]:
    """Lines that carry a uid, optionally restricted to some block types."""
    rows = [r for r in read_jsonl(PROCESSED / "lines.jsonl") if r.get("uid")]
    if blocks is not None:
        rows = [r for r in rows if r["block_type"] in blocks]
    return rows


def lines_by_uid() -> dict[str, dict]:
    return {r["uid"]: r for r in load_lines()}


def load_curated() -> list[dict]:
    return list(read_jsonl(PROCESSED / "events_curated.jsonl"))
