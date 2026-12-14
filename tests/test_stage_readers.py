"""Tests for source readers shared by the stages."""

import json
from typing import TYPE_CHECKING

from polmorfex.stages import common, stage02_word_relations

if TYPE_CHECKING:
    from pathlib import Path


def test_plain_jsonl_keeps_unicode_line_separator(tmp_path: Path) -> None:
    """U+2028 inside a JSON string does not split the record."""
    path = tmp_path / "data.jsonl"
    record = {"tokens": ["a\u2028b"], "lemmas": ["x"]}
    line = json.dumps(record, ensure_ascii=False) + "\r\n"
    path.write_bytes(line.encode())
    size = path.stat().st_size

    _, found = common._worker_nkjp_chunk(  # noqa: SLF001
        path, 0, size, include_forms=True
    )
    _, kept, _ = stage02_word_relations._worker_nkjp_chunk(  # noqa: SLF001
        path, 0, size, frozenset({"x"})
    )

    assert found == {"a\u2028b", "x"}
    assert kept == {("a\u2028b", "x")}
