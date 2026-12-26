"""Tests of the Stage 00b cleanup of ``plwordnet``."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_REL_KEY,
    PLWN_DC_TYPE_KEY,
    PLWN_ID_SUFFIXES,
)
from polmorfex.source_modules.plwordnet.cleanup.functions import (
    expand_id,
    shorten_id,
)
from polmorfex.source_modules.plwordnet.cleanup.plwn_relation import inverse_of
from tests.helpers import load_yaml_mapping
from tests.helpers import singleton_lists_write_manifest as write_manifest

if TYPE_CHECKING:
    from pathlib import Path

# The tests of the writing mechanisms use rows which the lists take.
pytestmark = pytest.mark.usefixtures("unlisted")

type Child = dict[str, Any]
type Summary = dict[str, Any]

NOTED = {
    "note": "Export compatibility: unresolved aspect orientation",
    PLWN_DC_DESC_KEY: "czystość",
    PLWN_DC_ID_KEY: "plwn:3425",
    PLWN_DC_REL_KEY: "other",
    PLWN_DC_TYPE_KEY: "plwn:3425",
}


def relation(
    level: str, target: str, rel_type: str, **dc: str
) -> dict[str, Any]:
    """Return a relation of a sense ("unt") or of a synset ("syn")."""
    tag = "SenseRelation" if level == "unt" else "SynsetRelation"
    return {
        "tag": tag,
        "attributes": {
            "target": f"plwn-{level}-{target}",
            "relType": rel_type,
            **dc,
        },
    }


def entry(
    number: int, senses: dict[str, tuple[str, list[Child]]], pos: str = "n"
) -> dict[str, Any]:
    """Return a raw entry; a sense is its synset and its children."""
    return {
        "position": number,
        "id": f"plwn-ent-{number}",
        "written_form": f"słowo{number}",
        "part_of_speech": pos,
        "record": {
            "tag": "LexicalEntry",
            "children": [
                {"tag": "Lemma"},
                *(
                    {
                        "tag": "Sense",
                        "attributes": {
                            "id": f"plwn-unt-{sense}",
                            "synset": f"plwn-syn-{synset}",
                        },
                        **({"children": children} if children else {}),
                    }
                    for sense, (synset, children) in senses.items()
                ),
            ],
        },
        "dataset": "plwordnet",
    }


def synset(
    position: int, name: str, children: list[Child], pos: str = "n"
) -> dict[str, Any]:
    """Return a raw synset."""
    return {
        "position": position,
        "id": f"plwn-syn-{name}",
        "record": {
            "tag": "Synset",
            "attributes": {
                "id": f"plwn-syn-{name}",
                "ili": "",
                "partOfSpeech": pos,
            },
            **({"children": children} if children else {}),
        },
        "dataset": "plwordnet",
    }


def export(
    tmp_path: Path,
    entries: list[dict[str, Any]],
    synsets: list[dict[str, Any]],
) -> tuple[Path, Summary]:
    """Run Stage 00b on the records; return its directory and tables."""
    raw = tmp_path / "raw"
    (raw / "plwordnet").mkdir(parents=True)
    tables = {}
    for table, records in (("lexical_entries", entries), ("synsets", synsets)):
        path = f"plwordnet/{table}.jsonl"
        (raw / path).write_text(
            "".join(json.dumps(record) + "\n" for record in records), "utf-8"
        )
        tables[table] = {
            "path": path,
            "columns": list(records[0]),
            "json_columns": ["record"],
        }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"plwordnet": {"wn.xml.gz": tables}}}), "utf-8"
    )
    write_manifest(tmp_path / "sources", "plwordnet")
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=tmp_path / "sources",
            output_dir=tmp_path / "out",
            sources=("plwordnet",),
        )
    )
    summary = load_yaml_mapping((tmp_path / "out/SUMMARY.yaml").read_text())
    return tmp_path / "out", summary["tables"]["plwordnet"]


def read_children(out: Path, tables: Summary) -> dict[str, list[Child]]:
    """Return the children of each sense and synset read back."""
    raw = RawSource(out, "plwordnet", tables)
    found = {}
    for row in raw.records("lexical_entries"):
        for sense in json.loads(row.cells["record"])["children"][1:]:
            found[sense["attributes"]["id"]] = sense.get("children", [])
    for row in raw.records("synsets"):
        record = json.loads(row.cells["record"])
        found[row.cells["id"]] = record.get("children", [])
    return found


def table_lines(path: Path) -> list[list[str]]:
    """Return the cells of the lines of a TSV without its header."""
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    return [line.split("\t") for line in lines]


def deferred_synsets(out: Path) -> list[tuple[str, str, str]]:
    """Return the id, reason and columns of each deferred synset."""
    path = out / "deferred/plwordnet/synsets.tsv"
    header = path.read_text(encoding="utf-8").splitlines()[0].split("\t")
    at = header.index("id")
    return [(row[at], row[-2], row[-1]) for row in table_lines(path)]


def test_relation_with_a_note_is_deferred_alone(tmp_path: Path) -> None:
    """The entry and the synset of a relation with a note stay."""
    out, tables = export(
        tmp_path,
        [
            entry(1, {"a": ("x", [relation("unt", "b", "other", **NOTED)])}),
            entry(2, {"b": ("y", [])}),
        ],
        [
            synset(3, "x", [relation("syn", "y", "other", **NOTED)]),
            synset(4, "y", []),
        ],
    )
    assert not any(read_children(out, tables).values())
    for level, table in (("unt", "sense"), ("syn", "synset")):
        source, target = ("a", "b") if level == "unt" else ("x", "y")
        path = out / f"deferred/plwordnet/{table}_relations.tsv"
        assert table_lines(path) == [
            [
                f"plwn-{level}-{source}",
                f"plwn-{level}-{target}",
                "other",
                *NOTED.values(),
                "export_compatibility",
            ]
        ]
    meta = tables["wn.xml.gz"]["synsets"]["deferred_synset_relations_file"]
    assert meta["reasons"] == {"export_compatibility": 1}


@pytest.mark.parametrize("missing", ["note", PLWN_DC_REL_KEY])
def test_note_without_its_attributes_is_refused(
    tmp_path: Path, missing: str
) -> None:
    """A note and ``dc:relation`` only come together."""
    dc = {key: value for key, value in NOTED.items() if key != missing}
    with pytest.raises(ValueError, match="Unexpected relation note in 'plwn"):
        export(
            tmp_path,
            [entry(1, {"a": ("x", [])})],
            [synset(2, "x", [relation("syn", "x", "other", **dc)])],
        )


def test_relation_with_identifier_comes_back(tmp_path: Path) -> None:
    """Types that share ``dc:type`` keep their own attributes."""
    children = [
        relation(
            "syn",
            target,
            "other",
            **{
                PLWN_DC_DESC_KEY: description,
                PLWN_DC_ID_KEY: number,
                PLWN_DC_TYPE_KEY: "derivation",
            },
        )
        for target, number, description in (
            ("y", "plwn:58", "mieszkaniec"),
            ("z", "plwn:3446", "obiekt_V-N"),
        )
    ]
    out, tables = export(
        tmp_path,
        [entry(1, {"a": ("x", []), "b": ("y", []), "c": ("z", [])})],
        [synset(2, "x", children), synset(3, "y", []), synset(4, "z", [])],
    )
    assert read_children(out, tables)["plwn-syn-x"] == children
    assert not (out / "deferred").exists()


def test_only_malformed_definitions_are_deferred(tmp_path: Path) -> None:
    """A stray mark or tag defers; a quote or bracket does not."""
    bad = ["og.", "lecytyna. <as3DD>", "$ suma", ". tytuł", ": kropka"]
    good = ['"cytat"', "{ } nawias", "< > nawias", "[ ] nawias", "(…) x"]
    names = [f"s{number}" for number in range(len(bad + good))]
    out, tables = export(
        tmp_path,
        [entry(1, {name: (name, []) for name in names})],
        [
            synset(number, name, [{"tag": "Definition", "text": text}])
            for number, (name, text) in enumerate(
                zip(names, bad + good, strict=True), start=2
            )
        ],
    )
    assert deferred_synsets(out) == [
        (f"plwn-syn-{name}", "malformed_definition", "definition")
        for name in names[: len(bad)]
    ]
    children = read_children(out, tables)
    assert [children.get(f"plwn-syn-{name}") for name in names] == [
        *(None for _ in bad),
        *([{"tag": "Definition", "text": text}] for text in good),
    ]


@pytest.mark.parametrize(
    ("relation_key", "inverse"),
    [
        ("hyponym", "hypernym"),
        ("hypernym", "hyponym"),
        ("is_caused_by:plwn:80", "causes:plwn:80"),
        ("causes:plwn:80", "is_caused_by:plwn:80"),
        ("other:plwn:19", "other:plwn:19"),
        ("other:plwn:80", ""),
        ("other:plwn:3447", ""),
        ("also", "also"),
        ("also:one_way", ""),
    ],
)
def test_inverse_keeps_the_number(relation_key: str, inverse: str) -> None:
    """Only listed relations have an inverse."""
    assert inverse_of(relation_key) == inverse


def test_inverse_relations_come_back_in_order(tmp_path: Path) -> None:
    """One side of a pair is stored and both sides are read."""
    number = {
        PLWN_DC_DESC_KEY: "fuzzynimia",
        PLWN_DC_TYPE_KEY: "plwn:19",
    }
    senses = {
        "a": [
            relation("unt", "b", "has_feminine"),
            relation("unt", "b", "other", **number),
            relation("unt", "c", "derivation"),
        ],
        "b": [
            relation("unt", "a", "feminine"),
            relation("unt", "a", "other", **number),
            {"tag": "Example", "text": "przykład"},
        ],
        "c": [relation("unt", "a", "derivation")],
    }
    # The rows are not in the order of the identifiers.
    synsets = {
        "z": [
            {"tag": "Definition", "text": "opis"},
            relation("syn", "x", "also"),
            relation("syn", "x", "hypernym"),
            relation("syn", "y", "eq_synonym"),
        ],
        "x": [relation("syn", "z", "hyponym")],
        "y": [
            relation("syn", "x", "also"),
            relation("syn", "z", "eq_synonym"),
        ],
    }
    # ``x`` and ``y`` point at each other; ``z`` only points at ``x``.
    synsets["x"].insert(0, relation("syn", "y", "also"))
    out, tables = export(
        tmp_path,
        [
            entry(1, {"a": ("z", senses["a"])}),
            entry(2, {"b": ("x", senses["b"]), "c": ("y", senses["c"])}),
        ],
        [
            synset(position, name, children)
            for position, (name, children) in enumerate(
                synsets.items(), start=3
            )
        ],
    )
    assert read_children(out, tables) == {
        **{f"plwn-unt-{name}": found for name, found in senses.items()},
        **{f"plwn-syn-{name}": found for name, found in synsets.items()},
    }
    types = table_lines(out / "plwordnet/relation_types.tsv")
    stored = {
        level: [
            types[int(line[1]) - 1][0]
            for line in table_lines(out / f"plwordnet/{level}_relations.tsv")
        ]
        for level in ("sense", "synset")
    }
    assert stored == {
        "sense": ["other:plwn:19", "derivation", "feminine"],
        "synset": ["also:one_way", "hypernym", "eq_synonym", "also"],
    }


@pytest.mark.parametrize(
    ("children", "message"),
    [
        ([relation("syn", "y", "hypernym")], "has no inverse"),
        ([relation("syn", "y", "hyponym")], "has no inverse"),
        ([relation("syn", "y", "similar")], "has no inverse"),
        ([relation("syn", "x", "similar")], "has no inverse"),
        ([relation("syn", "q", "also")], "unknown 'plwn-syn-q'"),
        ([relation("syn", "y", "also")] * 2, "Repeated or unsorted"),
    ],
)
def test_relation_that_cannot_come_back_is_refused(
    tmp_path: Path, children: list[Child], message: str
) -> None:
    """The writer names the synset whose relation breaks a rule."""
    with pytest.raises(ValueError, match=message) as error:
        export(
            tmp_path,
            [entry(1, {"a": ("x", []), "b": ("y", [])})],
            [synset(2, "x", children), synset(3, "y", [])],
        )
    assert "'plwn-syn-x'" in str(error.value)


def test_sense_of_unknown_synset_is_refused(tmp_path: Path) -> None:
    """``synset_row`` must point to a row of ``synsets.tsv``."""
    with pytest.raises(ValueError, match="'plwn-unt-b' of unknown 'plwn-syn"):
        export(
            tmp_path,
            [entry(1, {"a": ("x", []), "b": ("y", [])})],
            [synset(2, "x", [])],
        )


@pytest.mark.parametrize(
    ("node_id", "cell"),
    [
        ("f2642d44-aac4-11ed-aae5-0242ac130002", "f2642d44"),
        ("01511d72-aac5-11ed-aae5-0242ac130002", "01511d72+"),
        (
            "0a1b2c3d-1111-4222-8333-444455556666",
            "0a1b2c3d-1111-4222-8333-444455556666",
        ),
        ("7", "7"),
    ],
)
def test_short_identifier_comes_back(node_id: str, cell: str) -> None:
    """Only the two common endings are shortened."""
    assert shorten_id(node_id) == cell
    assert expand_id(cell, PLWN_ID_SUFFIXES) == node_id


def test_identifier_like_a_short_one_is_refused() -> None:
    """A source identifier must not read back as another one."""
    with pytest.raises(ValueError, match="Ambiguous"):
        shorten_id("f2642d44")


@pytest.mark.parametrize(
    ("synsets", "message"),
    [
        ([synset(2, "x", [], pos="v")], "'plwn-syn-x' is 'v', but .* 'n'"),
        (
            [synset(2, "x", []), synset(3, "y", [])],
            "'plwn-syn-y' has no sense",
        ),
        (
            [synset(2, "x", []), synset(4, "y", [])],
            "Gap in the synset numbers before 'plwn-syn-y'",
        ),
    ],
)
def test_synset_that_other_tables_do_not_give_is_refused(
    tmp_path: Path, synsets: list[dict[str, Any]], message: str
) -> None:
    """``position`` and ``part_of_speech`` must follow from the rows."""
    with pytest.raises(ValueError, match=message):
        export(tmp_path, [entry(1, {"a": ("x", [])})], synsets)


def test_senses_of_two_parts_of_speech_are_refused(tmp_path: Path) -> None:
    """All entries of a synset have its part of speech."""
    with pytest.raises(ValueError, match="'plwn-syn-x' has senses of"):
        export(
            tmp_path,
            [
                entry(1, {"a": ("x", [])}),
                entry(2, {"b": ("x", [])}, pos="v"),
            ],
            [synset(3, "x", [])],
        )


def test_derived_synset_columns_come_back(tmp_path: Path) -> None:
    """``part_of_speech`` is not stored; ``position`` is not read."""
    out, tables = export(
        tmp_path,
        [
            entry(1, {"a": ("y", [])}, pos="v"),
            entry(2, {"b": ("x", [])}, pos="a"),
        ],
        [synset(3, "x", [], pos="a"), synset(4, "y", [], pos="v")],
    )
    assert tables["wn.xml.gz"]["synsets"]["columns"] == [
        "id",
        "ili",
        "definition",
    ]
    rows = RawSource(out, "plwordnet", tables).records("synsets")
    assert [
        (
            "position" in row.cells,
            row.cells["id"],
            json.loads(row.cells["record"])["attributes"]["partOfSpeech"],
        )
        for row in rows
    ] == [(False, "plwn-syn-x", "a"), (False, "plwn-syn-y", "v")]


def test_texts_are_cleaned(tmp_path: Path) -> None:
    """Zero-width marks and space runs go; a thin space stays."""
    dirty = "\u200bczes\u0301c\u0301\xa0\xa0 sło\xadwo\u2009x\ufeff "
    clean = "cześć słowo\u2009x"
    raw = entry(1, {"a": ("x", [{"tag": "Example", "text": dirty}])})
    raw["written_form"] = "dwa\xa0 sło\u200bwa"
    out, tables = export(
        tmp_path,
        [raw],
        [
            synset(
                2,
                "x",
                [
                    {"tag": "Definition", "text": dirty},
                    {"tag": "Example", "text": dirty},
                ],
            )
        ],
    )
    children = read_children(out, tables)
    assert children["plwn-unt-a"] == [{"tag": "Example", "text": clean}]
    assert [child["text"] for child in children["plwn-syn-x"]] == [clean] * 2
    path = out / "plwordnet/lexical_entries.tsv"
    assert table_lines(path) == [["dwa słowa", "n"]]


def test_placeholder_and_repeated_examples(tmp_path: Path) -> None:
    """Marks and codes are deferred; a repeat in a sense is dropped."""
    bad = [".", "-", "0", "O", "xcs", "posp"]
    good = ["abcde", "Xcs", "posp.", "kotek", "PL"]
    examples = [
        {"tag": "Example", "text": text}
        for text in [*bad, *good, "kotek", " kotek"]
    ]
    out, tables = export(
        tmp_path,
        [entry(1, {"a": ("x", examples), "b": ("x", examples[-2:])})],
        [synset(2, "x", [])],
    )
    children = read_children(out, tables)
    assert [child["text"] for child in children["plwn-unt-a"]] == good
    assert [child["text"] for child in children["plwn-unt-b"]] == ["kotek"]
    path = out / "deferred/plwordnet/sense_examples.tsv"
    assert table_lines(path) == [
        ["plwn-unt-a", text, "placeholder_example"] for text in bad
    ]
    meta = tables["wn.xml.gz"]["lexical_entries"]
    assert (
        meta["plwordnet_entries"]["removed_duplicate_examples"]
        == len(examples[-2:]) + 1
    )


def test_definition_that_is_a_headword_is_deferred(tmp_path: Path) -> None:
    """A definition must say more than a headword of its synset."""
    names = ["x", "y", "z"]
    definitions = ["Słowo1.", "słowo1 i coś.", "słowo1"]
    out, tables = export(
        tmp_path,
        [
            entry(1, {"a": ("x", []), "b": ("y", [])}),
            entry(2, {"c": ("z", [])}),
        ],
        [
            synset(number, name, [{"tag": "Definition", "text": text}])
            for number, (name, text) in enumerate(
                zip(names, definitions, strict=True), start=3
            )
        ],
    )
    assert deferred_synsets(out) == [
        ("plwn-syn-x", "synonym_as_definition", "definition")
    ]
    children = read_children(out, tables)
    assert "plwn-syn-x" not in children
    assert [len(children[f"plwn-syn-{name}"]) for name in names[1:]] == [1, 1]


def test_relations_that_cannot_be_true_are_deferred(tmp_path: Path) -> None:
    """A reversed gender and two kinds of antonyms go; others stay."""
    male: dict[str, str] = {
        PLWN_DC_DESC_KEY: "męskość",
        PLWN_DC_TYPE_KEY: "plwn:3587",
    }
    forms = {
        "a": ("Złotowianka", "x", "n"),
        "b": ("Złotowianin", "y", "n"),
        "c": ("gwiazdor", "z", "n"),
        "d": ("gwiazda", "w", "n"),
        "e": ("duży", "s", "a"),
        "f": ("mały", "s", "a"),
        "g": ("razem", "r", "r"),
        "h": ("sam", "v", "a"),
    }
    senses = {
        "a": [relation("unt", "b", "other", **male)],
        "c": [relation("unt", "d", "other", **male)],
        "e": [relation("unt", "f", "anto_simple")],
        "f": [
            relation("unt", "e", "anto_simple"),
            relation("unt", "h", "anto_simple"),
        ],
        "g": [relation("unt", "h", "anto_gradable")],
        "h": [
            relation("unt", "f", "anto_simple"),
            relation("unt", "g", "anto_gradable"),
        ],
    }
    entries = []
    for number, (name, (form, found, pos)) in enumerate(forms.items(), 1):
        raw = entry(number, {name: (found, senses.get(name, []))}, pos=pos)
        entries.append(raw | {"written_form": form})
    synsets = {found: pos for _, found, pos in forms.values()}
    out, tables = export(
        tmp_path,
        entries,
        [
            synset(number, name, [], pos=pos)
            for number, (name, pos) in enumerate(
                synsets.items(), len(entries) + 1
            )
        ],
    )
    path = out / "deferred/plwordnet/sense_relations.tsv"
    assert [
        (row[0][-1], row[1][-1], row[-1]) for row in table_lines(path)
    ] == [
        ("a", "b", "reversed_relation"),
        ("e", "f", "antonym_in_synset"),
        ("f", "e", "antonym_in_synset"),
        ("g", "h", "antonym_across_parts_of_speech"),
        ("h", "g", "antonym_across_parts_of_speech"),
    ]
    children = read_children(out, tables)
    targets = {
        name: [
            child["attributes"]["target"][-1]
            for child in children[f"plwn-unt-{name}"]
        ]
        for name in forms
    }
    assert {name: found for name, found in targets.items() if found} == {
        "c": ["d"],
        "f": ["h"],
        "h": ["f"],
    }
    meta = tables["wn.xml.gz"]["lexical_entries"]
    assert meta["deferred_sense_relations_file"]["reasons"] == {
        "reversed_relation": 1,
        "antonym_in_synset": 2,
        "antonym_across_parts_of_speech": 2,
    }


def test_entries_have_no_position_or_id(tmp_path: Path) -> None:
    """A row number is not the number of an entry, so none is given."""
    out, tables = export(
        tmp_path,
        [entry(1, {"a": ("x", [])}), entry(2, {"b": ("x", [])})],
        [synset(3, "x", [])],
    )
    meta = tables["wn.xml.gz"]["lexical_entries"]
    assert meta["columns"] == ["written_form", "part_of_speech"]
    rows = RawSource(out, "plwordnet", tables).records("lexical_entries")
    assert [set(row.cells) & {"position", "id"} for row in rows] == [
        set(),
        set(),
    ]


def test_entry_out_of_its_row_is_refused(tmp_path: Path) -> None:
    """A ``position`` other than the row number would be lost."""
    with pytest.raises(ValueError, match="Entry 2 is not in row 1"):
        export(tmp_path, [entry(2, {"a": ("x", [])})], [synset(3, "x", [])])
