"""Regression tests for the Stage 00c/00d data-quality fixes."""

from io import StringIO
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.merged_sources.deduplication import (
    DedupStats,
    build_dedup_spec,
    subsume_undirected_relations,
)
from polmorfex.pipeline.parsed_sources.cleaning import (
    classify_row,
    clean_table_file,
    normalize_lexical_text,
)
from polmorfex.pipeline.parsed_sources.normalization import (
    normalize_enwikt_record_ctag,
    normalize_enwikt_tags,
    normalize_plwikt_related,
    split_ctag_columns,
)
from polmorfex.pipeline.parsed_sources.parsed_sources import (
    _emit_suffix_row,
    _write_plwn_relations_file,
)

if TYPE_CHECKING:
    from pathlib import Path

REL_COLS = (
    "source",
    "target",
    "relation_type",
    "source_pos",
    "target_pos",
    "affix_type",
    "affix",
)
UNDIR = "derywacja nieskierowana"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("alt\u2013prawicowców", "alt-prawicowców"),
        ("a\u2010b\u2011c\u2012d\u2014e\u2212f", "a-b-c-d-e-f"),
    ],
)
def test_dashes_are_unified(raw: str, expected: str) -> None:
    """Typographic dashes become ASCII hyphen."""
    assert normalize_lexical_text(raw) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("siarczan(VI)", ("deferred", "chemical_or_parenthesized")),
        ("ry(d)zykować", ("deferred", "chemical_or_parenthesized")),
        ("N,N,N-trimetyloglicyna", ("deferred", "comma_compound")),
        ("jebaćpiska?\U0001f914", ("removed", "disallowed_char")),
        ("#serbia", ("removed", "disallowed_char")),
        ("NZ$", ("removed", "disallowed_char")),
        ("E£", ("removed", "disallowed_char")),
        ("°F", ("removed", "disallowed_char")),
        ("R&B", ("removed", "disallowed_char")),
        ("a=b", ("removed", "disallowed_char")),
        ("E:", ("removed", "disallowed_char")),
        ("`cause", ("removed", "disallowed_char")),
        ("brumaire'a", None),
        ("high-life'y", None),
        ("DA-cie", None),
        ("doc.", None),
        ("k.p.a.", None),
        ("alt-prawicowców", None),
        ("agrément", ("deferred", "foreign_latin_diacritic")),
        ("18-godzinny", ("deferred", "number_compound")),
        ("bać się", ("deferred", "multiword")),
    ],
)
def test_classify_row_symbol_rules(
    value: str, expected: tuple[str, str] | None
) -> None:
    """New symbol rules and the whitelist keep valid words active."""
    verdict = classify_row("records", [("form", value)], "")
    assert (verdict[:2] if verdict else None) == expected


@pytest.mark.parametrize(
    ("rel_type", "reason"),
    [
        ("etymologia: zapożyczenie", "foreign_etymon"),
        ("etymologia: zapożyczenie książkowe", "foreign_etymon"),
        ("etymologia: zapożyczenie niezaadaptowane", "foreign_etymon"),
        ("etymologia: kalka", "foreign_etymon"),
        ("fraza", "phrase_residue"),
    ],
)
def test_relation_types_are_deferred(rel_type: str, reason: str) -> None:
    """Foreign etymons and phrase residue go to ``deferred``."""
    values = [("source", "fana"), ("target", "Fahne")]
    assert classify_row("relations", values, "", rel_type) == (
        "deferred",
        reason,
        "relation_type",
    )
    native = classify_row("relations", values, "", "etymologia: wyraz rodzimy")
    assert native is None


def test_plwn_derivation_is_canonical_and_pertainym_filtered(
    tmp_path: Path,
) -> None:
    """Undirected derivation is ordered; bad pertainyms are dropped."""
    src = tmp_path / "sense_relations.tsv"
    src.write_text(
        "sense_row\trelation_row\ttarget_row\n1\t1\t2\n3\t2\t4\n5\t2\t6\n",
        encoding="utf-8",
    )
    entries = [
        ("Afrykanin", "rzeczownik"),
        ("Afryka", "rzeczownik"),
        ("mistrzostwo", "rzeczownik"),
        ("moda", "rzeczownik"),
        ("alpejski", "przymiotnik"),
        ("Alpy", "rzeczownik"),
    ]
    senses = [1, 2, 3, 4, 5, 6]
    target = tmp_path / "relations.tsv"
    _write_plwn_relations_file(
        src, target, (entries, senses, ["derivation", "other:plwn:195"])
    )
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[1:] == [
        f"Afryka\tAfrykanin\t{UNDIR}\trzeczownik\trzeczownik",
        "alpejski\tAlpy\tprzymiotnik relacyjny\tprzymiotnik\trzeczownik",
    ]


def _rel(
    source: str, target: str, rel: str, src_pos: str = "", tgt_pos: str = ""
) -> tuple[str, ...]:
    return (source, target, rel, src_pos, tgt_pos, "", "")


def test_undirected_derivation_subsumed_by_directed() -> None:
    """Undirected rows vanish, moving dataset and POS to directed."""
    spec = build_dedup_spec("relations", REL_COLS)
    groups = {
        ("Afryka", "Afrykanin"): [
            ("plwordnet", _rel("Afryka", "Afrykanin", UNDIR, "rzeczownik", ""))
        ],
        ("Afrykanin", "Afryka"): [
            ("morphynet", _rel("Afrykanin", "Afryka", "derywacja"))
        ],
        ("kot", "pies"): [("plwordnet", _rel("kot", "pies", UNDIR))],
        ("a", "b"): [("plwordnet", _rel("a", "b", UNDIR))],
        ("b", "a"): [("morphynet", _rel("b", "a", "derywacja"))],
        ("c", "d"): [
            ("plwordnet", _rel("c", "d", UNDIR)),
            ("polish_wfn", _rel("c", "d", "derywacja")),
        ],
        ("d", "c"): [("morphynet", _rel("d", "c", "derywacja"))],
    }
    stats = DedupStats()
    subsume_undirected_relations(groups, spec, stats)
    assert stats.subsumed == 3  # noqa: PLR2004
    assert groups[("Afryka", "Afrykanin")] == []
    # POS moved after swapping sides: target_pos of directed row.
    assert (
        "plwordnet",
        _rel("Afrykanin", "Afryka", "derywacja", "", "rzeczownik"),
    ) in groups[("Afrykanin", "Afryka")]
    # no match: row stays
    assert groups[("kot", "pies")] == [
        ("plwordnet", _rel("kot", "pies", UNDIR))
    ]
    assert ("plwordnet", _rel("b", "a", "derywacja")) in groups[("b", "a")]
    # both directions matched
    assert groups[("c", "d")] == [
        ("polish_wfn", _rel("c", "d", "derywacja")),
        ("plwordnet", _rel("c", "d", "derywacja")),
    ]
    assert ("plwordnet", _rel("d", "c", "derywacja")) in groups[("d", "c")]


def test_tantum_categories_only_for_nouns() -> None:
    """Page-level tantum tokens skip verb forms, keep nouns."""
    _, verb = normalize_enwikt_tags("verb", ["future"], extra_tokens=("st",))
    assert "st" not in verb
    _, noun = normalize_enwikt_tags("noun", [], extra_tokens=("st",))
    assert "st" in noun
    _, verb_rec = normalize_enwikt_record_ctag(
        "verb", "pl", extra_tokens=("pt",)
    )
    assert "pt" not in verb_rec
    _, noun_rec = normalize_enwikt_record_ctag(
        "noun", "pl", extra_tokens=("pt",)
    )
    assert "pt" in noun_rec


def test_plwikt_related_numerals_get_pos() -> None:
    """Bare cardinal/ordinal tags yield numeral/adjective POS."""
    assert normalize_plwikt_related(["cardinal"]) == ("liczebnik", "numcard")
    assert normalize_plwikt_related(["ordinal"]) == (
        "przymiotnik",
        "numord",
    )


def test_depreciative_suffix_gets_noun_target_pos() -> None:
    """``forma deprecjatywna`` implies ``rzeczownik`` target POS."""
    ctag = "depr:pl:nom:m2"
    assert split_ctag_columns(ctag)[0].startswith("forma deprecjatywna")
    out = StringIO()
    active = [False] * 40
    _emit_suffix_row(
        out, set(), active, ("", "ca", "sufiks", ""), (ctag, "\n")
    )
    assert out.getvalue().split("\t")[3] == "rzeczownik"


def test_pos_feature_conflict_and_unknown_affix_type(tmp_path: Path) -> None:
    """Conflicting rows are deferred; valid exceptions stay active."""
    root = tmp_path / "00c"
    (root / "kaikki_plwiktionary").mkdir(parents=True)
    records = root / "kaikki_plwiktionary" / "records.tsv"
    records.write_text(
        "form\tlemma\tpos\todm.rodzaj\tczas.aspekt\n"
        "\tprymus\tprzysłówek\tmęski\t\n"
        "\tkontrahować\tprzymiotnik\t\tniedokonany\n"
        "\tzasilenie\trzeczownik\t\tdokonany\n"
        "\tdla\tprzyimek\t\t\n"
        "\tkot\trzeczownik\tmęski\t\n",
        encoding="utf-8",
    )
    outcome = clean_table_file(
        root, "kaikki_plwiktionary", "kaikki_plwiktionary/records.tsv"
    )
    assert outcome is not None
    assert outcome.rows == 3  # noqa: PLR2004
    assert outcome.deferred_rows == 2  # noqa: PLR2004
    deferred = (
        root / "deferred" / "kaikki_plwiktionary" / "records.tsv"
    ).read_text(encoding="utf-8")
    assert deferred.count("pos_feature_conflict") == 2  # noqa: PLR2004
    affixes = root / "kaikki_plwiktionary" / "affixes.tsv"
    affixes.write_text(
        "form\taffix\taffix_type\n\tksen\t\n\tkseno-\tprefiks\n",
        encoding="utf-8",
    )
    aff = clean_table_file(
        root, "kaikki_plwiktionary", "kaikki_plwiktionary/affixes.tsv"
    )
    assert aff is not None
    assert aff.rows == 1
    assert "unknown_affix_type" in (
        root / "deferred" / "kaikki_plwiktionary" / "affixes.tsv"
    ).read_text(encoding="utf-8")
