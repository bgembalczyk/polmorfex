"""Tests for Stage 03b stem expansion."""

from typing import TYPE_CHECKING

from polmorfex.stages.stage03b_expansion import (
    Stage03bOptions,
    build_stage03b,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_build_stage03b_substitutes_stem_splits(tmp_path: Path) -> None:
    """Stems are expanded recursively; affixes are left alone."""
    stage03a = tmp_path / "03a"
    stage03a.mkdir()
    (stage03a / "prefix_segmentations.tsv").write_text(
        "word\tmorphs\n"
        "antybohater\tanty+bohater\n"
        "pożar\tpo+żar\n"
        "przeciwpożarny\tprzeciw+pożarny\n",
        encoding="utf-8",
    )
    (stage03a / "suffix_segmentations.tsv").write_text(
        "word\tmorphs\n"
        "antybohaterski\tantybohater+ski\n"
        "pożarny\tpożar+ny\n"
        "ny\tn+y\n",
        encoding="utf-8",
    )

    stage02 = tmp_path / "02"
    stage02.mkdir()
    header = "word\tmorpheme\taffix_type\n"
    (stage02 / "derivations.tsv").write_text(
        header + "antybohaterski\tski\tsuffix\npożarny\tny\tsuffix\n",
        encoding="utf-8",
    )
    (stage02 / "ambiguous.tsv").write_text(header, encoding="utf-8")

    result = build_stage03b(
        Stage03bOptions(
            stage02_dir=stage02,
            stage03a_dir=stage03a,
            output_dir=tmp_path / "out",
        )
    )

    path = tmp_path / "out" / "segmentations.tsv"
    assert path.read_text(encoding="utf-8").splitlines() == [
        (
            "word\tmorph_1\ttype_1\tmorph_2\ttype_2\t"
            "morph_3\ttype_3\tmorph_4\ttype_4"
        ),
        "antybohater\tanty\tprefix\tbohater\tstem",
        "antybohaterski\tanty\tprefix\tbohater\tstem\tski\tsuffix",
        "ny\tn\tstem\ty\tother_affix",
        "pożar\tpo\tprefix\tżar\tstem",
        "pożarny\tpo\tprefix\tżar\tstem\tny\tsuffix",
        "przeciwpożarny\tprzeciw\tprefix\tpo\tprefix\tżar\tstem\tny\tsuffix",
    ]
    assert result.expanded == len(["ski", "pożarny", "przeciwpożarny"])
