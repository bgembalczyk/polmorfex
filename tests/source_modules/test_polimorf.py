"""Tests of the polimorf source package."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import RawSource
from tests.test_helpers import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier", "dataset")
COMMON = "nazwa_pospolita"
type Cells = tuple[str, ...]

KOT = ("kot", "kot", "subst:sg:nom:m2", COMMON, "")
FIRM = ("Żabka", "Żabka", "subst:sg:nom:f", f"{COMMON}|nazwa_firmy", "")
KTO = ("kto", "kto", "subst:sg:nom:m1", "", "")
PO = ("po", "po", "prep:loc", "", 'arch._(tylko_po_"ku")')


def export(
    tmp_path: Path, rows: Sequence[Cells]
) -> tuple[Path, dict[str, Any]]:
    """Export ``rows`` of Stage 00a, and return the 00b tables."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "polimorf", ["p.tab"], "git")
    raw = tmp_path / "raw"
    path = raw / "polimorf" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(
            json.dumps(
                dict(zip(COLUMNS, (*row, "polimorf"), strict=True)),
                ensure_ascii=False,
            )
            + "\n"
            for row in rows
        ),
        encoding="utf-8",
    )
    table = {
        "path": "polimorf/records.jsonl",
        "columns": list(COLUMNS),
        "json_columns": [],
    }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"polimorf": {"p.tab": {"records": table}}}}),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("polimorf",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    return out, summary["tables"]["polimorf"]


def stored(out: Path, name: str = "records") -> list[str]:
    """Return the lines of a table of Stage 00b, without the header."""
    path = out / "polimorf" / f"{name}.tsv"
    return path.read_text(encoding="utf-8").splitlines()[1:]


def restored(out: Path, tables: dict[str, Any]) -> list[Cells]:
    """Read the records back, and check their columns and numbers."""
    records = list(RawSource(out, "polimorf", tables).records("records"))
    assert [row.number for row in records] == list(range(1, len(records) + 1))
    assert all(tuple(row.cells) == COLUMNS for row in records)
    assert {row.cells["dataset"] for row in records} <= {"polimorf"}
    return [tuple(row.cells.values())[:-1] for row in records]


def escaped(row: Cells) -> Cells:
    """Return ``row`` with the quotes as a TSV cell has them."""
    return tuple(cell.replace('"', '\\"') for cell in row)


def test_defaults_and_tags_round_trip(tmp_path: Path) -> None:
    """Categories and tags are stored short and read back in full."""
    rows = [KOT, FIRM, KTO, PO]
    out, tables = export(tmp_path, rows)
    assert stored(out) == [
        "kot\tkot\t1\t\t",
        f"Żabka\tŻabka\t2\t{COMMON}|nazwa_firmy\t",
        "kto\tkto\t3\t-\t",
        'po\tpo\t4\t\tarch._(tylko_po_\\"ku\\")',
    ]
    assert stored(out, "tags_schemas") == [
        "1\tsubst:sg:nom:m2",
        "2\tsubst:sg:nom:f",
        "3\tsubst:sg:nom:m1",
        "4\tprep:loc",
    ]
    table = tables["p.tab"]["records"]
    assert table["constant_columns"] == {"dataset": "polimorf"}
    assert table["dictionary_columns"]["tag"]["json_columns"] == []
    assert table["default_values"] == {
        "name_category": {
            "value": COMMON,
            "tag_column": "tag",
            "tag_classes": ["subst", "depr"],
            "missing": "-",
        }
    }
    assert restored(out, tables) == [escaped(row) for row in rows]


def test_distant_duplicates_are_dropped(tmp_path: Path) -> None:
    """The first of equal rows stays, wherever the others are."""
    archaic = (*KOT[:4], "daw.")
    out, tables = export(tmp_path, [KOT, KTO, archaic, KOT, KTO, KOT])
    assert tables["p.tab"]["records"]["deduplicated_rows"] == len("KOT")
    assert restored(out, tables) == [KOT, KTO, archaic]


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (("kto", "kto", "subst:sg:nom:m1", "-", ""), "literal '-'"),
        (("iść", "iść", "inf:imperf", COMMON, ""), "with tag 'inf:imperf'"),
    ],
)
def test_unexpected_category_stops_the_export(
    tmp_path: Path, row: Cells, message: str
) -> None:
    """A category that could not be read back is an error."""
    with pytest.raises(ValueError, match=message):
        export(tmp_path, [row])


def test_reader_rejects_what_it_cannot_restore(tmp_path: Path) -> None:
    """Rules of other tables are not silently ignored."""
    out, tables = export(tmp_path, [KOT])
    table = tables["p.tab"]["records"]
    table["mapped_columns"] = {}
    with pytest.raises(ValueError, match="mapped_columns"):
        restored(out, tables)
    del table["mapped_columns"]
    del table["dictionary_columns"]
    with pytest.raises(ValueError, match="needs a dictionary"):
        restored(out, tables)
