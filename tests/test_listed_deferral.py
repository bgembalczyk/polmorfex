"""Tests of the user's lists which move whole records aside."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.listed_deferral import Condition
from polmorfex.pipeline.plwordnet_relations import (
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_TYPE_KEY,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.test_plwordnet_cleanup import (
    entry,
    export,
    relation,
    synset,
    table_lines,
)

if TYPE_CHECKING:
    from pathlib import Path


def rows_of(path: Path) -> list[dict[str, str]]:
    """Return the rows of a TSV as cells by column."""
    header, *lines = path.read_text(encoding="utf-8").splitlines()
    names = header.split("\t")
    return [dict(zip(names, line.split("\t"), strict=True)) for line in lines]


def reasons_of(path: Path, key: str) -> list[tuple[str, str]]:
    """Return the key and reason of each deferred row."""
    return [(row[key], row["defer_reason"]) for row in rows_of(path)]


def test_condition_tests() -> None:
    """A repeat is a filled cell with a repeated value."""
    repeated = frozenset({"a"})
    cases = [
        ("filled", "a", True),
        ("filled", "", False),
        ("empty", "", True),
        ("empty", "a", False),
        ("repeated", "a", True),
        ("repeated", "b", False),
        ("repeated", "", False),
    ]
    for test, cell, expected in cases:
        condition = Condition("reason", "column", test)  # type: ignore[arg-type]
        assert condition.holds(cell, repeated) is expected


IDENTIFIED = {
    PLWN_DC_DESC_KEY: "mieszkaniec",
    PLWN_DC_ID_KEY: "plwn:58",
    PLWN_DC_TYPE_KEY: "derivation",
}


def word(
    number: int, form: str, senses: dict[str, tuple[str, list[Any]]]
) -> dict[str, Any]:
    """Return a raw entry with its headword."""
    return entry(number, senses) | {"written_form": form}


def defined(
    position: int, name: str, text: str, *relations: dict[str, Any]
) -> dict[str, Any]:
    """Return a raw synset; an empty ``text`` gives no definition."""
    definition = [{"tag": "Definition", "text": text}] if text else []
    return synset(position, name, [*definition, *relations])


def test_plwordnet_records_and_what_points_at_them(tmp_path: Path) -> None:
    """Links to records which left are listed and not read back."""
    shared = {"tag": "Example", "text": "wspólny przykład"}
    own = {"tag": "Example", "text": "własny przykład"}
    entries = [
        word(
            1,
            "jeden",
            {
                "a": (
                    "x",
                    [
                        relation("unt", "b", "has_feminine"),
                        relation("unt", "c", "derivation"),
                        shared,
                        own,
                    ],
                ),
                "b": ("y", [relation("unt", "a", "feminine"), shared]),
            },
        ),
        word(2, "dub", {"c": ("x", [relation("unt", "a", "derivation")])}),
        # The only sense of ``s`` leaves with its entry.
        word(3, "dub", {"d": ("s", [])}),
        word(
            4,
            "cztery",
            {"e": ("z", []), "f": ("v", []), "g": ("w", [])},
        ),
    ]
    synsets = [
        defined(
            5,
            "x",
            "Pierwsza.",
            relation("syn", "s", "other", **IDENTIFIED),
            relation("syn", "s", "similar"),
            relation("syn", "y", "hypernym"),
        ),
        synset(
            6,
            "y",
            [
                {"tag": "Definition", "text": "Druga."},
                relation("syn", "x", "hyponym"),
            ],
        ),
        defined(7, "s", "Trzecia.", relation("syn", "x", "similar")),
        defined(8, "z", ""),
        defined(9, "v", "Czwarta."),
        defined(10, "w", "Czwarta."),
    ]
    synsets[1]["record"]["attributes"]["ili"] = "i1"
    out, tables = export(tmp_path, entries, synsets)
    deferred = out / "deferred/plwordnet"
    assert reasons_of(deferred / "synsets.tsv", "id") == [
        ("plwn-syn-y", "synset_with_ili"),
        ("plwn-syn-z", "missing_definition"),
        ("plwn-syn-v", "repeated_definition"),
        ("plwn-syn-w", "repeated_definition"),
    ]
    assert (
        reasons_of(deferred / "lexical_entries.tsv", "written_form")
        == [("dub", "repeated_written_form")] * 2
    )
    # ``b`` and ``e`` to ``g`` lost their synsets.
    assert [
        row["sense_id"][-1] for row in rows_of(deferred / "senses.tsv")
    ] == ["b", "e", "f", "g"]
    pairs = {
        table: [
            (row["source_id"][-1], row["target_id"][-1], row["defer_reason"])
            for row in rows_of(deferred / f"{table}.tsv")
        ]
        for table in ("sense_relations", "synset_relations")
    }
    assert pairs == {
        "sense_relations": [("a", "c", "deferred_endpoint")],
        "synset_relations": [
            ("x", "s", "relation_with_identifier"),
            ("x", "y", "deferred_endpoint"),
        ],
    }
    assert (
        reasons_of(deferred / "sense_examples.tsv", "text")
        == [("wspólny przykład", "repeated_text")] * 2
    )
    exceptions = out / "plwordnet/synset_pos_exceptions.tsv"
    assert table_lines(exceptions) == [["2", "n"]]
    types = rows_of(out / "plwordnet/relation_types.tsv")
    assert "dc_identifier" not in types[0]
    assert [row["relation"] for row in types] == [
        "feminine",
        "has_feminine",
        "similar",
    ]
    meta = tables["wn.xml.gz"]["synsets"]
    assert meta["dropped_columns"] == {"ili": ""}

    raw = RawSource(out, "plwordnet", tables)
    (one, four) = raw.records("lexical_entries")
    assert four.cells["written_form"] == "cztery"
    a, b = json.loads(one.cells["record"])["children"][1:]
    assert a["attributes"] == {"id": "plwn-unt-a", "synset": "plwn-syn-x"}
    assert b["attributes"] == {"id": "plwn-unt-b"}
    assert a["children"] == [relation("unt", "b", "has_feminine"), own]
    x, s = raw.records("synsets")
    assert json.loads(x.cells["record"]) == {
        "attributes": {"ili": "", "partOfSpeech": "n"},
        "children": [
            {"tag": "Definition", "text": "Pierwsza."},
            relation("syn", "s", "similar"),
        ],
    }
    assert json.loads(s.cells["record"])["attributes"]["partOfSpeech"] == "n"
