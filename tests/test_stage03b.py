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

    result = build_stage03b(
        Stage03bOptions(stage03a_dir=stage03a, output_dir=tmp_path / "out")
    )

    path = tmp_path / "out" / "segmentations.tsv"
    assert path.read_text(encoding="utf-8").splitlines() == [
        "word\tmorphs",
        "antybohater\tanty+bohater",
        "antybohaterski\tanty+bohater+ski",
        "ny\tn+y",
        "pożar\tpo+żar",
        "pożarny\tpo+żar+ny",
        "przeciwpożarny\tprzeciw+po+żar+ny",
    ]
    assert result.expanded == len(["ski", "pożarny", "przeciwpożarny"])
