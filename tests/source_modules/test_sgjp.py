"""Tests of the sgjp source package."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml, escape
from polmorfex.pipeline.sense_id import expand_row_values, split_id_columns_for
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.test_helpers import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from pathlib import Path

# The tests of the writing mechanisms use rows which the lists take.
pytestmark = pytest.mark.usefixtures("unlisted")


def test_sgjp_lemma_split_round_trip_and_errors(tmp_path: Path) -> None:
    """SGJP splits ``lemma:homonym`` and rejects malformed colons."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "sgjp", ["sgjp.tab"], "git")
    raw = tmp_path / "raw"
    sgjp_path = raw / "sgjp" / "records.jsonl"
    sgjp_path.parent.mkdir(parents=True)
    rows = [
        {"form": "kota", "lemma": "kot", "tag": "subst", "dataset": "sgjp"},
        {
            "form": "Abakanowicza",
            "lemma": "Abakanowicz:Sm1",
            "tag": "subst",
            "dataset": "sgjp",
        },
        {
            "form": "zrobi",
            "lemma": "zrobić:Vp~sę",
            "tag": "fin",
            "dataset": "sgjp",
        },
    ]
    sgjp_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "sgjp": {
                        "sgjp.tab": {
                            "records": {
                                "path": "sgjp/records.jsonl",
                                "columns": [
                                    "form",
                                    "lemma",
                                    "tag",
                                    "dataset",
                                ],
                                "json_columns": [],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("sgjp",),
        )
    )
    lines = (
        (out / "sgjp" / "records.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert lines == [
        "form\tlemma\thomonym\ttag",
        "kota\tkot\t\t1",
        "Abakanowicza\tAbakanowicz\tSm1\t1",
        "zrobi\tzrobić\tVp~sę\t2",
    ]
    out_summary = load_yaml_mapping(
        (out / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    sgjp_tables = out_summary["tables"]["sgjp"]
    restored = list(RawSource(out, "sgjp", sgjp_tables).records("records"))
    assert [r.cells["lemma"] for r in restored] == [
        "kot",
        "Abakanowicz:Sm1",
        "zrobić:Vp~sę",
    ]
    assert [r.cells["tag"] for r in restored] == ["subst", "subst", "fin"]
    assert all(r.cells["dataset"] == "sgjp" for r in restored)
    assert all("homonym" not in r.cells for r in restored)

    specs = split_id_columns_for("sgjp", ["form", "lemma"])
    for bad in (":Sm1", "kot:", "a:b:c"):
        with pytest.raises(ValueError, match="lemma"):
            expand_row_values(
                ["form", "lemma"], {"form": "x", "lemma": bad}, specs
            )


COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier", "dataset")


def cells_of(line: str) -> dict[str, str]:
    """Return the cells of ``form lemma tag [category [qualifier]]``."""
    values = [*line.split(), "", ""][: len(COLUMNS) - 1]
    values = ["" if value == "_" else value for value in values]
    return dict(zip(COLUMNS, (*values, "sgjp"), strict=True))


def export_sgjp(tmp_path: Path, lines: list[str]) -> Path:
    """Export the rows of ``lines`` in Stage 00b and return its root."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "sgjp", ["sgjp.tab"], "git")
    raw = tmp_path / "raw"
    (raw / "sgjp").mkdir(parents=True)
    (raw / "sgjp" / "records.jsonl").write_text(
        "".join(
            json.dumps(cells_of(line), ensure_ascii=False) + "\n"
            for line in lines
        ),
        encoding="utf-8",
    )
    table = {
        "path": "sgjp/records.jsonl",
        "columns": list(COLUMNS),
        "json_columns": [],
    }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"sgjp": {"sgjp.tab": {"records": table}}}}),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("sgjp",),
        )
    )
    return out


def table_summary(out: Path) -> dict[str, Any]:
    """Return the summary of the exported records table."""
    summary = load_yaml_mapping(
        (out / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    table: dict[str, Any] = summary["tables"]["sgjp"]["sgjp.tab"]["records"]
    return table


def stored_rows(out: Path, table: str = "records") -> list[list[str]]:
    """Return the physical rows of a table without its header."""
    text = (out / "sgjp" / f"{table}.tsv").read_text(encoding="utf-8")
    return [line.split("\t") for line in text.splitlines()[1:]]


def restored_rows(out: Path) -> list[dict[str, str]]:
    """Return the rows read back from the tables."""
    files = {"sgjp.tab": {"records": table_summary(out)}}
    return [
        record.cells
        for record in RawSource(out, "sgjp", files).records("records")
    ]


def assert_round_trip(out: Path, lines: list[str]) -> None:
    """Check that reading gives the rows of ``lines``, in any order."""

    def ordered(rows: list[dict[str, str]]) -> list[list[str]]:
        """Return the sorted cells of ``rows``."""
        return sorted([row[name] for name in COLUMNS] for row in rows)

    expected = [
        {name: escape(value) for name, value in cells_of(line).items()}
        for line in lines
    ]
    assert ordered(restored_rows(out)) == ordered(expected)


def test_sgjp_tags_and_default_category(tmp_path: Path) -> None:
    """Tags are plain text IDs and the usual category is left out."""
    lines = [
        "kot kot:Sm2 subst:sg:nom:m2 nazwa_pospolita",
        "kota kot:Sm2 subst:sg:gen.acc:m2 nazwa_pospolita",
        "koty kot:Sm2 depr:pl:nom:m2 nazwa_pospolita",
        "Abel Abel:Sm1 subst:sg:nom:m1 imię",
        "Abel Abel:Sm1~a subst:sg:nom:m1 nazwisko",
        "Bór Bór subst:sg:nom:m3 nazwa_geograficzna|nazwisko",
        "kto kto subst:sg:nom:m1",
        "ale ale conj _ daw.",
    ]
    out = export_sgjp(tmp_path, lines)
    summary = table_summary(out)
    assert summary["constant_columns"] == {"dataset": "sgjp"}
    tags = summary["dictionary_columns"]["tag"]
    assert tags["path"] == "sgjp/tags_schemas.tsv"
    assert tags["json_columns"] == []
    assert stored_rows(out, "tags_schemas")[0] == ["1", "subst:sg:nom:m2"]
    assert summary["conditional_defaults"] == {
        "name_category": {
            "from_column": "tag",
            "separator": ":",
            "classes": ["subst", "depr"],
            "default": "nazwa_pospolita",
            "missing": "-",
        }
    }
    assert summary["columns"] == ["form", "lexeme_row", "tag"]
    assert [row[1] for row in stored_rows(out)] == list("11123456")
    lexemes = summary["shared_cells"]
    assert lexemes["path"] == "sgjp/lexemes.tsv"
    assert lexemes["columns"] == [
        "lemma",
        "homonym",
        "name_category",
        "qualifier",
    ]
    position = lexemes["columns"].index("name_category")
    assert [row[position] for row in stored_rows(out, "lexemes")] == [
        "",
        "imię",
        "nazwisko",
        "nazwa_geograficzna|nazwisko",
        "-",
        "",
    ]
    assert_round_trip(out, lines)


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("kot kot subst:sg:nom:m2 -", "reserved"),
        ("ale ale conj -", "reserved"),
        ("ale ale conj nazwa_pospolita", "Unexpected 'name_category'"),
    ],
)
def test_sgjp_rejects_ambiguous_category(
    tmp_path: Path, line: str, message: str
) -> None:
    """A category that could not be read back stops the export."""
    with pytest.raises(ValueError, match=message):
        export_sgjp(tmp_path, [line])


NEGATED = [
    "robiony robić ppas:sg:nom.voc:m1.m2.m3:imperf:aff _ daw.",
    "nierobiony robić ppas:sg:nom.voc:m1.m2.m3:imperf:neg _ daw.",
    "robienie robić ger:sg:nom.acc:n:imperf:aff",
    "nierobienie robić ger:sg:nom.acc:n:imperf:neg",
    # Not a negated form: an adjective with a lemma of its own.
    "nierobotny nierobotny adj:sg:nom.voc:m1.m2.m3:pos",
]


def test_sgjp_negated_rows_are_restored(tmp_path: Path) -> None:
    """Negated forms are left out and made from the affirmative ones."""
    out = export_sgjp(tmp_path, NEGATED)
    assert [row[0] for row in stored_rows(out)] == [
        "robiony",
        "robienie",
        "nierobotny",
    ]
    meta = table_summary(out)["derived_row_families"]
    assert meta["rows"] + len(stored_rows(out)) == len(NEGATED)
    assert meta["families"]["negation"]["rules"] == [
        {
            "pattern": "(.+):aff",
            "rows": [{"tag": "\\1:neg", "prefix": "nie"}],
        }
    ]
    assert "exceptions_file" not in meta
    assert_round_trip(out, NEGATED)


def test_sgjp_scattered_lemma_has_no_false_exceptions(tmp_path: Path) -> None:
    """The rows of a lemma are paired even if they stand apart."""
    lines = [
        NEGATED[1],
        "kot kot subst:sg:nom:m2 nazwa_pospolita",
        NEGATED[0],
        "pies pies subst:sg:nom:m2 nazwa_pospolita",
        *NEGATED[2:4],
    ]
    out = export_sgjp(tmp_path, lines)
    assert [row[0] for row in stored_rows(out)] == [
        "kot",
        "robiony",
        "pies",
        "robienie",
    ]
    assert_round_trip(out, lines)


@pytest.mark.parametrize(
    ("line", "message"),
    [
        (NEGATED[0], "No '.*:neg' row of 'negation'"),
        (NEGATED[1], "No base row of 'negation'"),
    ],
)
def test_sgjp_unpaired_negation_stops_export(
    tmp_path: Path, line: str, message: str
) -> None:
    """An affirmative or negated form alone is an error."""
    with pytest.raises(ValueError, match=message):
        export_sgjp(tmp_path, [line, *NEGATED[2:]])


def past_rows(
    form: str, tag: str, endings: list[tuple[str, str]], rest: str = ""
) -> list[str]:
    """Return the rows of a base past form and of its ``endings``."""
    return [
        f"{form} x {tag}{rest}",
        *(f"{form}{end} x {derived}{rest}" for derived, end in endings),
    ]


# The tags, by number and gender, and endings of the personal forms.
SG_BY = [("cond:{}:pri:perf", "bym"), ("cond:{}:sec:perf", "byś")]
PL_BY = [("cond:{}:pri:perf", "byśmy"), ("cond:{}:sec:perf", "byście")]
TER = [("praet:{}:ter:perf", ""), ("cond:{}:ter:perf", "by")]
MASC = [("praet:{}:pri:perf", "em"), ("praet:{}:sec:perf", "eś")]
OTHER = [("praet:{}:pri:perf", "m"), ("praet:{}:sec:perf", "ś")]
PLURAL = [("praet:{}:pri:perf", "śmy"), ("praet:{}:sec:perf", "ście")]


@pytest.mark.parametrize(
    ("base", "endings"),
    [
        (("robił", "sg:m1.m2.m3", ""), [*TER, *SG_BY, *MASC]),
        (("bodł", "sg:m1.m2.m3", ":agl"), MASC),
        (("bódł", "sg:m1.m2.m3", ":nagl"), [*TER, *SG_BY]),
        (("robiła", "sg:f", ""), [*TER, *SG_BY, *OTHER]),
        (("robiło", "sg:n", ""), [*TER, *SG_BY, *OTHER]),
        (("robili", "pl:m1", ""), [*TER, *PL_BY, *PLURAL]),
        (("robiły", "pl:m2.m3.f.n", ""), [*TER, *PL_BY, *PLURAL]),
    ],
)
@pytest.mark.parametrize("aspect", ["perf", "imperf", "imperf.perf"])
def test_sgjp_personal_past_rows_are_restored(
    tmp_path: Path,
    base: tuple[str, str, str],
    endings: list[tuple[str, str]],
    aspect: str,
) -> None:
    """Only the base past forms are stored."""
    form, group, mark = base
    lines = past_rows(
        form,
        f"praet:{group}:{aspect}{mark}",
        [
            (tag.format(group).replace("perf", aspect), end)
            for tag, end in endings
        ],
        " _ daw.",
    )
    out = export_sgjp(tmp_path, lines)
    assert [row[0] for row in stored_rows(out)] == [form]
    meta = table_summary(out)["derived_row_families"]
    assert meta["rows"] == len(endings)
    assert "exceptions_file" not in meta
    assert_round_trip(out, lines)


def test_sgjp_agl_pair(tmp_path: Path) -> None:
    """The two base forms of a verb give different personal forms."""
    lines = [
        "bodł bość praet:sg:m1.m2.m3:imperf:agl _ przest.",
        "bodłem bość praet:sg:m1.m2.m3:pri:imperf _ przest.",
        "bodłeś bość praet:sg:m1.m2.m3:sec:imperf _ przest.",
        "bódł bość praet:sg:m1.m2.m3:imperf:nagl _ przest.",
        "bódł bość praet:sg:m1.m2.m3:ter:imperf _ przest.",
        "bódłby bość cond:sg:m1.m2.m3:ter:imperf _ przest.",
        "bódłbym bość cond:sg:m1.m2.m3:pri:imperf _ przest.",
        "bódłbyś bość cond:sg:m1.m2.m3:sec:imperf _ przest.",
    ]
    out = export_sgjp(tmp_path, lines)
    assert [row[0] for row in stored_rows(out)] == ["bodł", "bódł"]
    assert_round_trip(out, lines)


def test_sgjp_past_exceptions(tmp_path: Path) -> None:
    """Missing forms are listed, and forms without a base are kept."""
    lines = [
        "kot kot subst:sg:nom:m2 nazwa_pospolita",
        "dniało dnieć praet:sg:n:imperf",
        "dniało dnieć praet:sg:n:ter:imperf",
        "dniałoby dnieć cond:sg:n:ter:imperf",
        "mdliło mdlić:V1 praet:sg:n:imperf",
        "mdliło mdlić:V1 praet:sg:n:ter:imperf",
        "mdliłoby mdlić:V1 cond:sg:n:ter:imperf",
        "mdliłom mdlić:V1 praet:sg:n:pri:imperf _ daw.",
    ]
    out = export_sgjp(tmp_path, lines)
    summary = table_summary(out)
    family = summary["derived_row_families"]["families"]["personal_past"]
    assert [
        family[name] for name in ("rows", "exceptions", "rows_without_base")
    ] == [4, 8, 1]
    exceptions = summary["derived_row_families"]["exceptions_file"]
    assert exceptions["path"] == "sgjp/derived_rows_exceptions.tsv"
    # Row 2 is ``dniało`` and row 3 ``mdliło`` in the stored table.
    assert stored_rows(out, "derived_rows_exceptions") == [
        [str(row), f"{pos}:sg:n:{person}:imperf"]
        for row in (2, 3)
        for pos in ("cond", "praet")
        for person in ("pri", "sec")
    ]
    assert_round_trip(out, lines)


def test_sgjp_lexemes_differ_by_qualifier(tmp_path: Path) -> None:
    """A lexeme is a lemma, homonym, category and qualifier."""
    lines = [
        "zamek zamek:Sm3~a subst:sg:nom:m3 nazwa_pospolita",
        "zamku zamek:Sm3~a subst:sg:loc:m3 nazwa_pospolita",
        "zamka zamek:Sm3~a subst:sg:gen:m3 nazwa_pospolita daw.",
        "zamek zamek:Sm3~b subst:sg:nom:m3 nazwa_pospolita",
        'ku ku prep:dat _ arch._(tylko_po_"ku")',
    ]
    out = export_sgjp(tmp_path, lines)
    assert [row[:-1] for row in stored_rows(out)] == [
        ["zamek", "1"],
        ["zamku", "1"],
        ["zamka", "2"],
        ["zamek", "3"],
        ["ku", "4"],
    ]
    assert stored_rows(out, "lexemes")[1] == ["zamek", "Sm3~a", "", "daw."]
    assert_round_trip(out, lines)
