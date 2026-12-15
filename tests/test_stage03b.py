"""Tests for Stage 03b word list."""

from typing import TYPE_CHECKING

from polmorfex.stages.stage03b_words import (
    Stage03bOptions,
    build_stage03b,
    find_chain,
)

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

    (stage03a / "no_cut.tsv").write_text(
        "word\nplagiat\nauto\n", encoding="utf-8"
    )
    (stage03a / "deferred").mkdir()
    (stage03a / "deferred" / "several_cuts.tsv").write_text(
        "word\tmorphs\n", encoding="utf-8"
    )
    (stage03a / "stems.tsv").write_text(
        "morph\twords\nauto\t1\nplagiat\t1\nabdykow\t1\n",
        encoding="utf-8",
    )

    result = build_stage03b(
        Stage03bOptions(stage03a_dir=stage03a, output_dir=tmp_path / "out")
    )

    lines = result.words_path.read_text(encoding="utf-8").splitlines()
    assert lines == ["word", "aaronita", "abdykować", "pożar"]
    chain = find_chain("autoplagiat", frozenset({"aut", "plagiat"}), ("o",), 3)
    assert chain == (0, 11, ("aut", "o", "plagiat"))
    assert find_chain("autoplagiat", frozenset({"aut"}), ("o",), 3) is None
    compounds = result.words_path.with_name("compounds.tsv")
    assert compounds.read_text(encoding="utf-8").splitlines() == [
        "word\tbefore\tchain\tafter\tstems"
    ]
    assert result.words["total"] == len(lines) - 1
