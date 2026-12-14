"""Tests for source readers shared by the stages."""

import json
from typing import TYPE_CHECKING

import pytest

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


@pytest.mark.parametrize(
    "content",
    ["x\ty\nfoo\t1\n", "lemma\tin_sgjp\nfoo\n"],
)
def test_load_stage_tsv_rejects_malformed_file(
    content: str,
    tmp_path: Path,
) -> None:
    """A wrong header or short row is an error, not empty masks."""
    path = tmp_path / "lemmas.tsv"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match=r"lemmas\.tsv"):
        common.load_stage_tsv(path)


def test_broken_source_row_names_the_file(tmp_path: Path) -> None:
    """A row without enough columns reports which file is broken."""
    path = tmp_path / "broken.tab"
    path.write_text("onlyform\n", encoding="utf-8")
    task = ("tab_chunk", path, 0, path.stat().st_size, 4, False)

    with pytest.raises(ValueError, match=r"broken\.tab"):
        common._run_task(task)  # noqa: SLF001


def test_identity_pair_does_not_make_word_ambiguous() -> None:
    """Only non-identity pairs count towards multi-lemma deferral."""
    pairs = {("rad", "rad"): 4, ("rad", "rada"): 4}

    part = stage02_word_relations._partition_relations(  # noqa: SLF001
        pairs, {}
    )

    assert part.inflections == {("rad", "rada"): 4}
    assert part.identity_forms == {"rad": 4}
    assert not part.deferred_multi_lemma_infl
