"""Tests for lossless Kaikki EN/PL normalization in Stage 00c."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.parsed_parquet import Written
from polmorfex.readers.base.entry import Feature
from polmorfex.source_modules._families.kaikki.constants import (
    KAIKKI_LISTS,
    PL_LISTS,
)
from polmorfex.source_modules._families.kaikki.entries import kaikki_entries
from tests.test_helpers import TWO, read_entries

if TYPE_CHECKING:
    from pathlib import Path


def test_kaikki_preserves_affixes_with_forms_and_metadata() -> None:
    """Prefixes, suffixes and interfixes keep AffixInfo and forms."""
    data = {
        "word": "-owy",
        "pos": "suffix",
        "pos_title": "przyrostek",
        "tags": ["morpheme"],
        "etymology_text": "From Proto-Slavic *-ovъ.",
        "etymology_templates": [
            {"name": "bor", "args": {"1": "pl", "2": "sla-pro", "3": "*-ovъ"}}
        ],
        "head_templates": [{"name": "pl-suf", "args": {"1": "adj"}}],
        "categories": [{"name": "Polish suffixes"}],
        "senses": [{"glosses": ["forms relational adjectives"]}],
        "forms": [
            {"form": "-ewy", "tags": ["alternative"]},
            {
                "form": "-owego",
                "source": "declension",
                "tags": ["genitive", "singular"],
            },
        ],
        "derived": [{"word": "domowy"}],
    }
    ((entry, field),) = kaikki_entries(data, None, tuple(KAIKKI_LISTS))
    assert field == "word"
    assert entry.form == ""
    assert entry.pos == "suffix"
    assert entry.affix == "owy:suffix"
    affix_info = entry.affix_info
    assert affix_info is not None
    assert affix_info.name == "-owy"
    assert affix_info.kind == "suffix"
    assert affix_info.variants == ("-ewy",)
    assert affix_info.meaning_en == "forms relational adjectives"
    assert affix_info.examples == ("domowy",)
    assert affix_info.editions == ("en",)
    assert entry.labels == ("Polish suffixes",)
    assert [a.form for a in entry.analyses] == ["-owy", "-ewy", "-owego"]
    assert any(
        t.kind == "head" and t.name == "pl-suf" for t in entry.templates
    )
    assert any(r.other == "domowy" for r in entry.relations)
    assert any(r.other == "-owego" for r in entry.relations)


def test_kaikki_skips_punctuation_and_symbols() -> None:
    """Non-lexical punctuation and symbols remain skipped."""
    assert not list(kaikki_entries({"word": ".", "pos": "punct"}, None, ()))
    assert not list(kaikki_entries({"word": "§", "pos": "symbol"}, None, ()))


def test_kaikki_preserves_parent_relations_on_non_inflected_forms() -> None:
    """Non-inflected forms keep typed parent links and original tags."""
    data = {
        "word": "pies",
        "pos": "noun",
        "forms": [
            {"form": "psa", "source": "declension", "tags": ["genitive"]},
            {"form": "piesek", "tags": ["diminutive"]},
            {"form": "psisko", "tags": ["augmentative"]},
            {"form": "psi", "tags": ["adjective"]},
            {"form": "psio", "tags": ["adverb", "derived"]},
            {"form": "pieski", "tags": ["alternative", "obsolete"]},
            {"form": "p.", "tags": ["abbreviation"]},
            {"form": "psina", "tags": ["dialectal"]},
        ],
    }
    entries = {
        entry.form: entry
        for entry, field in kaikki_entries(data, None, ())
        if field == "forms"
    }
    assert entries["psa"].lemma == "pies"
    assert entries["psa"].relations[0].relation == "inflection"

    expected = {
        "piesek": ("derivation", "forms:diminutive", "reverse"),
        "psisko": ("derivation", "forms:augmentative", "reverse"),
        "psi": ("derivation", "forms:adjective", "reverse"),
        "psio": ("derivation", "forms:adverb", "reverse"),
        "pieski": ("variant", "forms:historical", "symmetric"),
        "p.": ("variant", "forms:abbreviation", "symmetric"),
        "psina": ("variant", "forms:regional", "symmetric"),
    }
    for form, (rel_kind, src, direction) in expected.items():
        entry = entries[form]
        assert entry.lemma == ""
        (rel,) = entry.relations
        assert (
            rel.word,
            rel.other,
            rel.relation,
            rel.source,
            rel.direction,
        ) == (
            "pies",
            form,
            rel_kind,
            src,
            direction,
        )
        assert rel.tags


def test_kaikki_classifies_aspect_and_gender_relations() -> None:
    """Aspectual and feminine/masculine forms get distinct relations."""
    verb = {
        "word": "robić",
        "pos": "verb",
        "forms": [{"form": "zrobić", "tags": ["perfective"]}],
    }
    (_, _), (pf, _) = kaikki_entries(verb, None, ())
    assert pf.relations[0].relation == "aspect"
    assert pf.relations[0].source == "forms:aspect"
    assert pf.relations[0].tags == ("perfective",)

    pron = {
        "word": "on",
        "pos": "pron",
        "forms": [{"form": "ona", "tags": ["feminine"]}],
    }
    (_, _), (fem, _) = kaikki_entries(pron, None, ())
    assert fem.relations[0].relation == "derivation"
    assert fem.relations[0].source == "forms:feminine"
    assert fem.relations[0].word == "on"


def test_kaikki_keeps_single_word_forms_of_multiword_headwords() -> None:
    """Multi-word headwords emit their single-word forms with parent."""
    data = {
        "word": "spienić się",
        "pos": "verb",
        "forms": [
            {
                "form": "spieniony",
                "source": "conjugation",
                "tags": ["participle", "passive"],
            },
            {
                "form": "spienię się",
                "source": "conjugation",
                "tags": ["first-person", "singular"],
            },
        ],
    }
    pairs = list(kaikki_entries(data, None, ()))
    assert len(pairs) == TWO
    head, form_entry = pairs[0][0], pairs[1][0]
    assert head.form == ""
    assert head.analyses[0].form == "spienić się"
    assert form_entry.form == "spieniony"
    assert form_entry.lemma == ""
    assert Feature("parent", "spienić się") in form_entry.analyses[0].features
    (rel,) = form_entry.relations
    assert (rel.word, rel.other, rel.relation) == (
        "spienić się",
        "spieniony",
        "inflection",
    )


def test_kaikki_preserves_inflection_table_structure() -> None:
    """Table headers become Templates and forms keep table grouping."""
    data = {
        "word": "potrafić",
        "pos": "verb",
        "forms": [
            {
                "form": "imperfective",
                "source": "conjugation",
                "tags": ["table-tags"],
            },
            {
                "form": "pl-conj-ai-VIa",
                "source": "conjugation",
                "tags": ["inflection-template"],
            },
            {
                "form": "potrafię",
                "source": "conjugation",
                "tags": ["first-person", "present"],
            },
            {
                "form": "perfective",
                "source": "conjugation",
                "tags": ["table-tags"],
            },
            {
                "form": "pl-conj-ap-VIa",
                "source": "conjugation",
                "tags": ["inflection-template"],
            },
            {
                "form": "potrafię",
                "source": "conjugation",
                "tags": ["first-person", "future"],
            },
        ],
    }
    pairs = list(kaikki_entries(data, None, ()))
    head = pairs[0][0]
    tables = [t for t in head.templates if t.kind == "inflection_table"]
    assert len(tables) == TWO
    assert tables[0].name == "pl-conj-ai-VIa"
    assert json.loads(tables[0].args)["table_tags"] == "imperfective"
    assert tables[1].name == "pl-conj-ap-VIa"
    assert json.loads(tables[1].args)["table_tags"] == "perfective"

    first_feats = dict(pairs[1][0].analyses[0].features)
    second_feats = dict(pairs[2][0].analyses[0].features)
    assert first_feats["table_id"] == "1"
    assert first_feats["table_index"] == "1"
    assert first_feats["table_template"] == "pl-conj-ai-VIa"
    assert first_feats["table_tags"] == "imperfective"
    assert second_feats["table_id"] == "2"
    assert second_feats["table_tags"] == "perfective"


def test_kaikki_keeps_categories_multiword_relations_and_extra(
    tmp_path: Path,
) -> None:
    """Categories, multi-word relations, extras round-trip Parquet."""
    data = {
        "word": "kot",
        "pos": "noun",
        "categories": [
            {
                "name": "Język polski",
                "kind": "other",
                "parents": ["Języki"],
                "source": "w",
                "orig": "polski",
            }
        ],
        "senses": [
            {
                "glosses": ["zwierzę"],
                "form_of": [{"word": "koty", "extra": "archaic"}],
                "alt_of": [{"word": "koth", "extra": "16th c."}],
            }
        ],
        "related": [
            {"word": "koci"},
            {"word": "kot w butach", "tags": ["idiom"]},
        ],
    }
    pairs = list(kaikki_entries(data, "inflection", PL_LISTS))
    head = pairs[0][0]
    assert head.labels == ("Język polski",)
    assert len(head.fields) == 1
    assert head.fields[0].name == "category"
    assert any(r.other == "kot w butach" for r in head.relations)
    assert Feature("form_of_extra", "koty: archaic") in head.senses[0].fields
    assert Feature("alt_of_extra", "koth: 16th c.") in head.senses[0].fields

    # Verify full Parquet round-trip.
    parquet_path = tmp_path / "entries.parquet"
    items = [
        Normalized(
            entry, Row({"source_table": "records", "source_field": field})
        )
        for entry, field in pairs
    ]
    Written.write_parquet(parquet_path, "kaikki_plwiktionary", items)
    loaded = read_entries(parquet_path)
    assert len(loaded) == len(pairs)
    assert loaded[0].labels == ("Język polski",)
    assert any(r.other == "kot w butach" for r in loaded[0].relations)


@pytest.mark.parametrize(
    ("tags", "lemma"),
    [
        (["diminutive", "feminine", "form-of"], "śrubeczka"),
        (["augmentative", "form-of"], "śrubeczka"),
        (["diminutive", "genitive", "form-of"], "śrubka"),
    ],
)
def test_diminutive_is_its_own_lemma(tags: list[str], lemma: str) -> None:
    """A size tag without a case keeps the headword as the lemma."""
    data = {
        "word": "śrubeczka",
        "pos": "noun",
        "senses": [{"tags": tags, "form_of": [{"word": "śrubka"}]}],
    }
    ((entry, _),) = kaikki_entries(data, None, ())
    assert entry.lemma == lemma
