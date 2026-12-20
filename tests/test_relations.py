"""Tests for the relations between all words of Stage 01."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.relations import entry_details, entry_relations
from polmorfex.pipeline.word_relations import (
    WordRelationsOptions,
    build_word_relations,
)
from polmorfex.pipeline.words import WordsOptions, collect_words
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import Analysis, Relation
from tests.test_base_lemmas_and_relations import create_fixture_sources
from tests.test_helpers import stage_fixture

if TYPE_CHECKING:
    from pathlib import Path


def test_an_entry_relates_a_form_to_its_lemma() -> None:
    """The same word and an agglutinate relate nothing."""
    found = list(entry_relations(Entry("Koty", "kot")))
    assert found == [("koty", "kot", "inflection")]
    assert not list(entry_relations(Entry("kot", "Kot")))
    assert not list(entry_relations(Entry("śmy", "być", "aglt:pl:pri")))


def test_a_formation_relates_a_word_to_its_bases() -> None:
    """Affixes and the word itself are not bases."""
    found = list(entry_relations(Entry("słownik", formation="słowo+-nik")))
    assert found == [("słownik", "słowo", "derivation")]
    compound = Entry("wodospad", formation="woda+spadać")
    assert [key[1] for key in entry_relations(compound)] == [
        "woda",
        "spadać",
    ]


def test_links_name_a_pair_of_words() -> None:
    """Symmetric relations are stored once, whichever way read."""
    for pair in (("kot", "koci"), ("koci", "kot")):
        link = Entry(pair[0], links=((*pair, "family"),))
        assert list(entry_relations(link)) == [("koci", "kot", "family")]
    sub = Entry("pies", links=(("pies", "ssak", "hypernym"),))
    assert list(entry_relations(sub)) == [("pies", "ssak", "hypernym")]


def test_relations_cover_the_word_list(tmp_path: Path) -> None:
    """Sampled rows name open-licensed sources only."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    collect_words(
        WordsOptions(
            parsed_sources_dir=stage_fixture(
                sources_dir, downloads_dir, tmp_path
            ),
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "words",
            workers=1,
        )
    )
    result = build_word_relations(
        WordRelationsOptions(
            parsed_sources_dir=stage_fixture(
                sources_dir, downloads_dir, tmp_path
            ),
            words_dir=tmp_path / "words",
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "out",
            workers=1,
        )
    )
    header, *rows = (
        (tmp_path / "out" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert header == "word\tother\trelation\tsources\tdetail"
    assert rows == sorted(rows)
    pairs = {tuple(row.split("\t")[:3]) for row in rows}
    assert ("słowa", "słowo", "inflection") in pairs
    sample = (tmp_path / "out" / "sample_relations.tsv").read_text(
        encoding="utf-8"
    )
    assert "słowa\tsłowo\tinflection\t" in sample
    assert result.relations["words_with_relation"]


def test_every_analysis_of_a_token_gives_a_relation() -> None:
    """A token with two lemmas is inflected from both."""
    entry = Entry(
        "mama",
        "mama",
        analyses=(
            Analysis("mama"),
            Analysis("mamić"),
            Analysis("x", form="y"),
        ),
    )
    assert {key[1] for key in entry_relations(entry)} == {"mamić"}


def test_relation_names_of_the_source_are_kept_as_detail() -> None:
    """The name plWordNet gives a relation goes to the detail."""
    entry = Entry(
        "",
        links=(("kotek", "kot", "derivation"),),
        relations=(
            Relation("kotek", "kot", "derivation", source="diminutive"),
            Relation("a", "b", "", source="has_diminutive"),
        ),
    )
    assert list(entry_details(entry)) == [
        ("kotek", "kot", "derivation", "diminutive")
    ]
