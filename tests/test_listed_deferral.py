"""Tests of the user's lists which move whole records aside."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.listed_deferral import Condition
from tests.helpers import (
    AFF,
    FIRM,
    IDENTIFIED,
    KOT,
    KTO,
    NEG,
    PO,
    affix,
    annotated,
    defined,
    export_plwordnet,
    export_polimorf,
    export_sgjp,
    export_source,
    reasons_of,
    relation,
    rows_of,
    stored,
    stored_rows,
    synset,
    table_lines,
    table_summary,
    word,
)

if TYPE_CHECKING:
    from pathlib import Path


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


def test_sgjp_lexemes_leave_with_all_their_rows(tmp_path: Path) -> None:
    """Derived rows of a listed lexeme are deferred, not lost."""
    kept = [
        "kot kot subst:sg:nom:m2 nazwa_pospolita",
        "ale ale conj",
    ]
    past = "praet:sg:m1.m2.m3"
    aside = [
        ("Kot Kot:Sm1 subst:sg:nom:m1 nazwisko", "lemma_with_homonym"),
        (
            "Abel Abel subst:sg:nom:m1 imię daw.",
            "lexeme_with_name_category",
        ),
        # No category in the source is ``-`` in the table.
        ("kto kto subst:sg:nom:m1", "lexeme_with_name_category"),
        (
            "bity bić ppas:sg:nom:m1:imperf:aff _ daw.",
            "lexeme_with_qualifier",
        ),
        (
            "niebity bić ppas:sg:nom:m1:imperf:neg _ daw.",
            "lexeme_with_qualifier",
        ),
        (f"bił bić {past}:imperf _ daw.", "lexeme_with_qualifier"),
        (f"bił bić {past}:ter:imperf _ daw.", "lexeme_with_qualifier"),
        (
            "biłby bić cond:sg:m1.m2.m3:ter:imperf _ daw.",
            "lexeme_with_qualifier",
        ),
    ]
    out = export_sgjp(tmp_path, [*kept, *(line for line, _ in aside)])
    deferred = out / "deferred/sgjp/records.tsv"
    assert reasons_of(deferred, "form") == [
        (line.split()[0], reason) for line, reason in aside
    ]
    assert rows_of(deferred)[0]["lemma"] == "Kot:Sm1"
    assert stored_rows(out, "lexemes") == [["kot"], ["ale"]]
    shared = table_summary(out)["shared_cells"]
    assert shared["dropped_columns"] == {
        "homonym": "",
        "name_category": "",
        "qualifier": "",
    }


def test_sgjp_scattered_rows_are_paired_without_deferred_ones(
    tmp_path: Path,
) -> None:
    """A lemma in two places loses only its listed lexeme."""
    plain = [
        "robiony robić ppas:sg:nom:m1:imperf:aff",
        "nierobiony robić ppas:sg:nom:m1:imperf:neg",
    ]
    listed = [f"{line} _ daw." for line in plain]
    other = "ale ale conj"
    out = export_sgjp(
        tmp_path, [plain[0], other, listed[0], listed[1], plain[1]]
    )
    assert [row[0] for row in stored_rows(out)] == [
        "robiony",
        "ale",
    ]
    assert len(rows_of(out / "deferred/sgjp/records.tsv")) == len(listed)


def test_polimorf_lexemes_with_category_or_qualifier(tmp_path: Path) -> None:
    """Only ``lemma`` is left in the lexemes."""
    kept = [KOT, ("ale", "ale", "conj", "", "")]
    rows = [
        *kept,
        FIRM,
        PO,
        KTO,
        AFF,
        NEG,
    ]
    out, _tables = export_polimorf(tmp_path, rows)
    assert reasons_of(out / "deferred/polimorf/records.tsv", "form") == [
        ("Żabka", "lexeme_with_name_category"),
        ("po", "lexeme_with_qualifier"),
        ("kto", "lexeme_with_name_category"),
        ("czytany", "lexeme_with_qualifier"),
        ("nieczytany", "lexeme_with_qualifier"),
    ]
    assert stored(out, "lexemes") == ["kot", "ale"]


def test_unisegments_listed_records(tmp_path: Path) -> None:
    """Each listed column is counted and tested on its own."""
    records = [
        annotated("dom", "dom"),
        annotated("psa", "p1"),
        annotated("psa", "p2"),
        annotated("kota", "kot"),
        annotated("kotu", "kot"),
        annotated("u", "u", upos="", feats="Person=1"),
        annotated("my", "my", feats="Person=1|PronType=Prs"),
        annotated("kto", "kto", feats="PronType=Int"),
        annotated("nim", "on", feats="Variant=Long"),
    ]
    out, tables = export_source(tmp_path, "unisegments_metamorphosis", records)
    deferred = out / "deferred/unisegments_metamorphosis/records.tsv"
    assert reasons_of(deferred, "form") == [
        ("psa", "repeated_form"),
        ("psa", "repeated_form"),
        ("kota", "repeated_lemma"),
        ("kotu", "repeated_lemma"),
        ("u", "missing_upos"),
        ("my", "form_with_person"),
        ("kto", "form_with_pron_type"),
        ("nim", "form_with_other_feats"),
    ]
    table = tables["data.tsv"]["records"]
    assert table["dropped_columns"] == {
        "person": "",
        "pron_type": "",
        "other_feats": "",
    }
    assert not (deferred.parent / "records_items.tsv").exists()


def test_prefix_conditions_and_dropped_columns(tmp_path: Path) -> None:
    """The first condition gives the reason; ``sources`` is ``en``."""
    records = [
        affix("prefix", "a"),
        affix("prefix", "b", variants="bb", meaning_en="-"),
        affix("prefix", "c", meaning_en="-"),
        affix("prefix", "d", meaning_pl="o", sources="en,pl"),
        affix("prefix", "e", source_languages="-"),
        affix("prefix", "f", etymology_pl="gr", sources="pl"),
    ]
    for record in records:
        record["dataset"] = "wiktionary_prefixes"
    out, tables = export_source(tmp_path, "wiktionary_prefixes", records)
    deferred = out / "deferred/wiktionary_prefixes/records.tsv"
    assert reasons_of(deferred, "prefix") == [
        ("b", "affix_with_variants"),
        ("c", "missing_meaning_en"),
        ("d", "affix_with_meaning_pl"),
        ("e", "missing_source_languages"),
        ("f", "affix_with_etymology_pl"),
    ]
    assert rows_of(deferred)[0]["meaning_en"] == "-"
    table = tables["data.tsv"]["records"]
    assert table["dropped_columns"]["sources"] == "en"


def test_suffix_repeats_are_counted_in_records_only(tmp_path: Path) -> None:
    """``suffix_forms`` is not counted; a deferred record is."""
    records = [
        affix("suffix", "a"),
        affix("suffix", "b", meaning_en="twice"),
        affix("suffix", "c", meaning_en="twice"),
        affix("suffix", "d", meaning_en="once more", variants="dd"),
        affix("suffix", "e", meaning_en="once more"),
        affix(
            "suffix",
            "f",
            meaning_en="about a",
            variants="-",
            meaning_pl="-",
            source_languages="-",
            examples="-",
        )
        | {"kind": "suffix_form"},
    ]
    for record in records:
        record["dataset"] = "wiktionary_suffixes"
        record.setdefault("kind", "suffix")
    out, _tables = export_source(tmp_path, "wiktionary_suffixes", records)
    deferred = out / "deferred/wiktionary_suffixes/records.tsv"
    assert reasons_of(deferred, "suffix") == [
        ("b", "repeated_meaning_en"),
        ("c", "repeated_meaning_en"),
        ("d", "affix_with_variants"),
        ("e", "repeated_meaning_en"),
    ]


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
    out, tables = export_plwordnet(tmp_path, entries, synsets)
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
