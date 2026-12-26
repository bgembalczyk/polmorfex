"""Tests of the polimorf source package."""

import json
from typing import TYPE_CHECKING, Any

import pyarrow.parquet as pq
import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.parsed_sources import (
    ParsedSources,
    ParsedSourcesOptions,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.source_words.table_writers.table_files import (
    TableFiles,
)
from tests.helpers import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

# The tests of the writing mechanisms use rows which the lists take.
pytestmark = pytest.mark.usefixtures("unlisted")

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
    SourceWords.export(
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
    """Read the records back, and check their columns."""
    records = list(RawSource(out, "polimorf", tables).records("records"))
    assert all(set(row.cells) == set(COLUMNS) for row in records)
    assert {row.cells["dataset"] for row in records} <= {"polimorf"}
    return [tuple(row.cells[name] for name in COLUMNS[:-1]) for row in records]


def escaped(row: Cells) -> Cells:
    """Return ``row`` with the quotes as a TSV cell has them."""
    return tuple(cell.replace('"', '\\"') for cell in row)


def test_defaults_and_tags_round_trip(tmp_path: Path) -> None:
    """Categories and tags are stored short and read back in full."""
    rows = [KOT, FIRM, KTO, PO]
    out, tables = export(tmp_path, rows)
    assert stored(out) == [
        "kot\t1\t1",
        "Żabka\t2\t2",
        "kto\t3\t3",
        "po\t4\t4",
    ]
    assert stored(out, "lexemes") == [
        "kot\t\t",
        f"Żabka\t{COMMON}|nazwa_firmy\t",
        "kto\t-\t",
        'po\t\tarch._(tylko_po_\\"ku\\")',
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
    assert table["conditional_defaults"]["name_category"]["classes"] == [
        "subst",
        "depr",
    ]
    assert restored(out, tables) == [escaped(row) for row in rows]


def test_distant_duplicates_are_dropped(tmp_path: Path) -> None:
    """The first of equal rows stays, wherever the others are."""
    archaic = (*KOT[:4], "daw.")
    unique = [KOT, KTO, archaic]
    repeated = [KOT, KTO, KOT]
    out, tables = export(tmp_path, [*unique, *repeated])
    dropped = tables["p.tab"]["records"]["deduplicated_rows"]
    assert dropped == len(repeated)
    assert restored(out, tables) == unique


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (
            ("kto", "kto", "subst:sg:nom:m1", "-", ""),
            "'-' of 'name_category' is reserved",
        ),
        (
            ("iść", "iść", "inf:imperf", COMMON, ""),
            "for 'tag' outside subst, depr",
        ),
    ],
)
def test_unexpected_category_stops_the_export(
    tmp_path: Path, row: Cells, message: str
) -> None:
    """A category that could not be read back is an error."""
    with pytest.raises(ValueError, match=message):
        export(tmp_path, [row])


def test_a_lexeme_is_stored_once(tmp_path: Path) -> None:
    """Forms share a lexeme only if all of its columns agree."""
    form = ("kota", *KOT[1:2], "subst:sg:gen:m2", COMMON, "")
    rows = [KOT, form, (*form[:4], "daw."), (*form[:2], "adv", "", "")]
    out, tables = export(tmp_path, rows)
    assert stored(out) == [
        "kot\t1\t1",
        "kota\t1\t2",
        "kota\t2\t2",
        "kota\t1\t3",
    ]
    assert stored(out, "lexemes") == ["kot\t\t", "kot\t\tdaw."]
    assert restored(out, tables) == rows


def test_a_lexeme_number_must_be_its_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A number that would be read as another row stops the export."""
    monkeypatch.setattr(TableFiles, "write_row", lambda *_: None)
    with pytest.raises(ValueError, match="would be read as '2'"):
        export(tmp_path, [KOT, KTO])


AFF = ("czytany", "czytać", "ppas:sg:nom:m1:imperf:aff", "", "rzad.")
NEG = ("nieczytany", "czytać", "ppas:sg:nom:m1:imperf:neg", "", "rzad.")


def test_negated_rows_are_derived(tmp_path: Path) -> None:
    """Rows with ``:neg`` are not stored, and follow ``:aff``."""
    own = ("nieczuły", "nieczuły", "adj:sg:nom:m1:pos", "", "")
    out, tables = export(tmp_path, [NEG, KOT, AFF, NEG, own])
    assert stored(out) == [
        "kot\t1\t1",
        "czytany\t2\t2",
        "nieczuły\t3\t3",
    ]
    table = tables["p.tab"]["records"]
    assert table["deduplicated_rows"] == 1
    families = table["derived_row_families"]["families"]
    assert families["negation"]["rows"] == 1
    assert restored(out, tables) == [KOT, AFF, NEG, own]


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([KOT, NEG], "No base row of 'negation'"),
        ([AFF, KOT], "No 'ppas:.*:neg' row of 'negation'"),
        ([AFF, (*NEG[:4], "")], "No base row of 'negation'"),
        ([AFF, ("czytany", *NEG[1:])], "No base row of 'negation'"),
    ],
)
def test_unpaired_negation_stops_the_export(
    tmp_path: Path, rows: list[Cells], message: str
) -> None:
    """A dictionary where the rule does not hold is not exported."""
    with pytest.raises(ValueError, match=message):
        export(tmp_path, rows)
    assert not (tmp_path / "words").exists()


def test_personal_past_is_derived_after_duplicates(tmp_path: Path) -> None:
    """A repeated base row is folded once, a missing form is listed."""
    base = ("brakło", "braknąć", "praet:sg:n:perf", "", "")
    third = ("brakło", "braknąć", "praet:sg:n:ter:perf", "", "")
    first = ("brakłom", "braknąć", "praet:sg:n:pri:perf", "", "")
    second = ("brakłoś", "braknąć", "praet:sg:n:sec:perf", "", "")
    cond = ("brakłoby", "braknąć", "cond:sg:n:ter:perf", "", "")
    rows = [base, base, third, third, second, cond]
    out, tables = export(tmp_path, rows)
    assert stored(out) == ["brakło\t1\t1"]
    assert stored(out, "derived_rows_exceptions") == [
        f"1\t{tag}"
        for tag in (
            "cond:sg:n:pri:perf",
            "cond:sg:n:sec:perf",
            "praet:sg:n:pri:perf",
        )
    ]
    table = tables["p.tab"]["records"]
    assert table["deduplicated_rows"] == len([base, third])
    assert first not in restored(out, tables)
    assert sorted(restored(out, tables)) == sorted([base, third, second, cond])


def test_entries_are_the_same_as_in_the_source(tmp_path: Path) -> None:
    """Stage 00c sees every row once, with its category and quotes."""
    rows = [NEG, KOT, FIRM, KTO, PO, AFF, KOT]
    out, _ = export(tmp_path, rows)
    normalized = tmp_path / "normalized"
    ParsedSources.parse(
        ParsedSourcesOptions(
            source_words_dir=out,
            sources_dir=tmp_path / "sources",
            output_dir=normalized,
        )
    )
    table = pq.read_table(normalized / "polimorf" / "entries.parquet")
    entries = [(row["form"], row["lemma"]) for row in table.to_pylist()]
    assert entries == [row[:2] for row in (KOT, FIRM, KTO, PO, AFF, NEG)]
