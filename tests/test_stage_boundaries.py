"""Tests for the sorting and key checks at the edges of Stage 04."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import load_yaml, require_order
from polmorfex.pipeline import build_morph_inventory
from polmorfex.pipeline.runner import (
    DEPENDENCIES,
    STAGE_BY_NAME,
    STAGE_DIRS,
    STAGE_SPECS,
    STAGES,
    StageDefinition,
    validate_stage_specs,
)
from tests.test_morph_inventory import setup_fixture_stages

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline import MorphInventoryOptions

INFLECTIONS = "inflection_segmentations.tsv"
RELATIONS = "inflections.tsv"


def integrity(opts: MorphInventoryOptions) -> dict[str, dict[str, object]]:
    """Build Stage 04 and return the integrity part of its summary."""
    result = build_morph_inventory(opts)
    summary = load_yaml(result.summary_path.read_text("utf-8"))
    found: dict[str, dict[str, object]] = summary["integrity"]
    return found


def edit(path: Path, change: object) -> None:
    """Rewrite the rows of ``path`` (not its header) by ``change``."""
    lines = path.read_text("utf-8").splitlines()
    body = change(lines[1:])  # type: ignore[operator]
    path.write_text("\n".join([lines[0], *body]) + "\n", encoding="utf-8")


def test_the_plain_fixture_has_only_the_known_gaps(tmp_path: Path) -> None:
    """Only the two lemmas the fixture leaves out of 03a are counted."""
    found = integrity(setup_fixture_stages(tmp_path))
    assert set(found) == {"lemma_not_in_base_lemmas"}
    assert found["lemma_not_in_base_lemmas"]["count"] == 2  # noqa: PLR2004


def test_an_unsorted_table_stops_the_join(tmp_path: Path) -> None:
    """A join of unsorted tables would lose rows, so it fails."""
    opts = setup_fixture_stages(tmp_path)
    edit(opts.inflections_seg_dir / INFLECTIONS, lambda rows: rows[::-1])
    with pytest.raises(ValueError, match=r"inflection_segmentations.*sorted"):
        build_morph_inventory(opts)


def test_a_repeated_key_stops_the_join(tmp_path: Path) -> None:
    """The same ``(word, lemma)`` twice is not a valid join key."""
    opts = setup_fixture_stages(tmp_path)
    edit(
        opts.inflections_seg_dir / INFLECTIONS, lambda rows: [*rows, rows[-1]]
    )
    with pytest.raises(ValueError, match="repeated"):
        build_morph_inventory(opts)


def test_an_unsorted_relation_table_stops_the_join(tmp_path: Path) -> None:
    """The relation side of the join is checked as well."""
    opts = setup_fixture_stages(tmp_path)
    edit(opts.word_relations_dir / RELATIONS, lambda rows: rows[::-1])
    with pytest.raises(ValueError, match=r"inflections.tsv.*sorted"):
        build_morph_inventory(opts)


def test_a_missing_relation_row_is_counted(tmp_path: Path) -> None:
    """A form with no relation row gets no metadata, and says so."""
    opts = setup_fixture_stages(tmp_path)
    edit(
        opts.word_relations_dir / RELATIONS,
        lambda rows: [row for row in rows if not row.startswith("domowego")],
    )
    found = integrity(opts)
    assert found["missing_inflection_row"]["count"] == 1
    assert found["missing_inflection_row"]["examples"] == ["domowego/domowy"]


def test_a_lemma_outside_stage_03a_is_counted(tmp_path: Path) -> None:
    """Rows of a lemma that Stage 03a does not list are reported."""
    opts = setup_fixture_stages(tmp_path)
    edit(
        opts.base_lemmas_dir / "lemmas.tsv",
        lambda rows: [row for row in rows if not row.startswith("domowy")],
    )
    found = integrity(opts)
    assert "domowy" in found["lemma_not_in_base_lemmas"]["examples"]  # type: ignore[operator]


def test_a_surface_that_differs_from_its_word_is_counted(
    tmp_path: Path,
) -> None:
    """Morphs that do not spell the word are reported."""
    opts = setup_fixture_stages(tmp_path)
    edit(
        opts.inflections_seg_dir / INFLECTIONS,
        lambda rows: [
            row.replace("domow\t\tego", "domo\t\tego") for row in rows
        ],
    )
    found = integrity(opts)
    examples = found["surface_differs_from_word"]["examples"]
    assert examples == ["domowego=dom+o+ego"]


def test_a_repeated_key_in_a_lookup_table_is_counted(tmp_path: Path) -> None:
    """A key that two rows share would overwrite the first: counted."""
    opts = setup_fixture_stages(tmp_path)
    edit(
        opts.derivations_seg_dir / "suffix_segmentations.tsv",
        lambda rows: [*rows, rows[0]],
    )
    found = integrity(opts)
    assert found["duplicate_key:suffix_segmentations.tsv"]["count"] == 1


def test_require_order_names_the_row() -> None:
    """The error names the label, the row and the keys."""
    rows = [("a",), ("c",), ("b",)]
    with pytest.raises(
        ValueError, match=r"demo: row 3 \('b',\) is not sorted"
    ):
        list(require_order(rows, lambda row: row, "demo"))
    assert list(require_order(rows[:2], lambda row: row, "demo")) == rows[:2]
    twice = [("a",), ("a",)]
    assert (
        list(require_order(twice, lambda row: row, "d", unique=False)) == twice
    )


def test_stage_specs_derive_tables_and_reject_invalid_dag() -> None:
    """``STAGE_SPECS`` is the single source of truth for stage DAG."""
    validate_stage_specs()
    assert len(STAGE_SPECS) == len(STAGES) == len(STAGE_DIRS)
    assert len(DEPENDENCIES) == len(STAGE_SPECS)
    assert STAGE_BY_NAME["04"].depends_on == (
        "00c",
        "02",
        "03a",
        "03b",
        "03c",
        "03d",
    )
    for idx, spec in enumerate(STAGE_SPECS):
        assert tuple(STAGES[i] for i in DEPENDENCIES[idx]) == spec.depends_on

    with pytest.raises(ValueError, match="Duplicate stage name"):
        validate_stage_specs(
            (StageDefinition("00a", "a", ()), StageDefinition("00a", "b", ()))
        )
    with pytest.raises(ValueError, match="unknown or later stage"):
        validate_stage_specs(
            (
                StageDefinition("00a", "a", ("00b",)),
                StageDefinition("00b", "b", ()),
            )
        )
