"""Tests for Stage 03b word list."""

from typing import TYPE_CHECKING

from polmorfex.stages.stage03b_words import Stage03bOptions, build_stage03b

if TYPE_CHECKING:
    from pathlib import Path


def test_build_stage03b_lists_words_of_both_tables(tmp_path: Path) -> None:
    """Words of both tables end up in one sorted list."""
    stage03a = tmp_path / "03a"
    stage03a.mkdir()
    (stage03a / "prefix_segmentations.tsv").write_text(
        "word\tmorphs\npożar\tpo+żar\n", encoding="utf-8"
    )
    (stage03a / "suffix_segmentations.tsv").write_text(
        "word\tmorphs\naaronita\taaron+ita\nabdykować\tabdykow+ać\n",
        encoding="utf-8",
    )

    result = build_stage03b(
        Stage03bOptions(stage03a_dir=stage03a, output_dir=tmp_path / "out")
    )

    lines = result.words_path.read_text(encoding="utf-8").splitlines()
    assert lines == ["word", "aaronita", "abdykować", "pożar"]
    assert result.words["total"] == len(lines) - 1
