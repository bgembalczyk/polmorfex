"""Tests for Stage 03b stem expansion."""

from typing import TYPE_CHECKING

from polmorfex.stages.stage03b_expansion import (
    Stage03bOptions,
    build_stage03b,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_build_stage03b_substitutes_stem_splits(tmp_path: Path) -> None:
    """Stems and affixes are expanded; long fragments are cut first."""
    stage03a = tmp_path / "03a"
    stage03a.mkdir()
    (stage03a / "prefix_segmentations.tsv").write_text(
        "word\tmorphs\n"
        "antybohater\tanty+bohater\n"
        "pożar\tpo+żar\n"
        "przeciwpożarny\tprzeciw+pożarny\n"
        "przeciw\tprze+ciw\n",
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
        Stage03bOptions(
            stage03a_dir=stage03a,
            output_dir=tmp_path / "out",
        )
    )

    path = tmp_path / "out" / "segmentations.tsv"
    header, *rows = path.read_text(encoding="utf-8").splitlines()
    assert header.split("\t")[:7] == [
        "word",
        "split_1",
        "split_2",
        "split_3",
        "split_4",
        "split_5",
        "morph_1",
    ]
    last = {
        row.split("\t")[0]: [cell for cell in row.split("\t")[1:6] if cell]
        for row in rows
    }
    assert last["antybohaterski"] == ["anty+bohaterski", "anty+bohater+ski"]
    assert last["ny"] == ["n+y"]
    assert last["przeciwpożarny"] == [
        "przeciwpo+żarny",
        "przeciw+po+żarny",
        "prze+ciw+po+żarny",
        "prze+ciw+po+żar+ny",
        "prze+ciw+po+żar+n+y",
    ]
    assert rows[-1].split("\t")[6:] == [
        "prze",
        "prefix",
        "ciw",
        "prefix",
        "po",
        "prefix",
        "żar",
        "stem",
        "n",
        "suffix",
        "y",
        "suffix",
    ]
    assert result.expanded == len(["ski", "pożarny", "przeciwpożarny"])
