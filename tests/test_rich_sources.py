"""Tests of what Stage 00c keeps of corpora and dictionaries."""

import json

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.readers.base.entry import Feature, Node
from polmorfex.source_modules._families.kaikki.entries import kaikki_entries
from polmorfex.source_modules._families.morfeusz.entries import tab_entry
from polmorfex.source_modules._families.wiktionary_affixes.adapter import (
    affixes,
)
from polmorfex.source_modules.ccpl.adapter import ccpl
from polmorfex.source_modules.nkjp1m.adapter import nkjp
from polmorfex.source_modules.obserwatorium_uw.functions import uw_entries
from polmorfex.source_modules.polish_wfn.adapter import wfn
from polmorfex.source_modules.unisegments_metamorphosis.adapter import (
    unisegments,
)


def test_dictionary_keeps_source_values_that_normalizing_loses() -> None:
    """``a,b`` is not ``a|b`` and ``nazwa_pospolita`` is not nothing."""
    entry = tab_entry(
        ["kot", "kot:s1", "subst:sg:nom:m2", "nazwa_pospolita", "daw.,pot."]
    )
    assert entry.qualifiers == "daw.|pot."
    assert entry.source_qualifiers == "daw.,pot."
    assert entry.source_category == "nazwa_pospolita"
    plain = tab_entry(["kot", "kot", "subst:sg:nom:m2", "", "pot."])
    assert plain.source_category == plain.source_qualifiers == ""


def test_nkjp_token_keeps_its_levels_place_and_spacing() -> None:
    """Both parts of speech, the sentence and the position are kept."""
    row = {
        "word": "drzwi",
        "lemmas": json.dumps("drzwi"),
        "tags": json.dumps("subst:pl:acc:n:pt"),
        "poses": json.dumps("subst"),
        "cposes": json.dumps("N"),
        "nps": "true",
        "source_row": "7",
        "token_index": "2",
    }
    (entry,) = nkjp(Row(row))
    (analysis,) = entry.analyses
    assert (analysis.pos, analysis.coarse_pos) == ("subst", "N")
    assert analysis.tag == "subst:pl:acc:n:pt"
    context = entry.context
    assert context is not None
    assert (context.sentence, context.position) == (7, 2)
    assert context.no_space_before is True


def test_ccpl_token_keeps_every_analysis_with_its_tag() -> None:
    """Each lemma stays bound to its tag; the first is the entry's."""
    lex = [
        {
            "tag": "lex",
            "children": [
                {"tag": "base", "text": base},
                {"tag": "ctag", "text": ctag},
            ],
        }
        for base, ctag in (("mama", "subst:sg:nom:f"), ("mamić", "fin:sg:ter"))
    ]
    token = {"tag": "tok", "children": [{"tag": "orth", "text": "mama"}, *lex]}
    row = {"token_record": json.dumps(token), "ns": "false"}
    ((entry, _),) = ccpl([Row(row)])
    assert [(a.lemma, a.tag) for a in entry.analyses] == [
        ("mama", "subst:sg:nom:f"),
        ("mamić", "fin:sg:ter"),
    ]
    assert entry.lemma == "mama"
    context = entry.context
    assert context is not None
    assert context.no_space_after is False


def test_unisegments_keeps_features_upos_and_character_spans() -> None:
    """The features of a lemma and the exact spans reach the entry."""
    annotation = {
        "UD_feats": "Case=Nom|Number=Sing",
        "segmentation": [{"span": [0, 1, 2, 3, 4]}, {"span": [5]}],
    }
    row = {
        "form": "angela",
        "lemma": "Angela",
        "upos": "PROPN",
        "segmentation": "angel + a",
        "annotation_json": json.dumps(annotation),
    }
    (entry,) = unisegments(Row(row))
    (analysis,) = entry.analyses
    assert analysis.pos == "PROPN"
    assert [(f.name, f.value) for f in analysis.features] == [
        ("Case", "Nom"),
        ("Number", "Sing"),
    ]
    assert [(m.text, m.start, m.end) for m in entry.morphs] == [
        ("angel", 0, 5),
        ("a", 5, 6),
    ]
    assert entry.morphs[0].span == (0, 1, 2, 3, 4)


def test_kaikki_keeps_senses_templates_forms_and_phrases() -> None:
    """The headword has its senses, and the forms that are phrases."""
    data = {
        "word": "kot",
        "pos": "noun",
        "pos_title": "rzeczownik",
        "tags": ["masculine"],
        "etymology_texts": ["prasł."],
        "etymology_links": [["kot", "kot#pl"]],
        "senses": [
            {
                "id": "pl-kot-1",
                "sense_index": "1.1",
                "glosses": ["zwierzę"],
                "raw_tags": ["zool."],
                "topics": ["zoology"],
                "form_of": [{"word": "kotek"}],
            }
        ],
        "forms": [
            {"form": "kota", "tags": ["genitive"], "sense_index": "1.1"},
            {"form": "bardziej kot", "tags": ["comparative"]},
        ],
        "related": [{"word": "kotek", "sense_index": "1.1", "tags": ["x"]}],
    }
    pairs = list(kaikki_entries(data, "declension", ("related",)))
    head = pairs[0][0]
    assert head.senses[0].id == "pl-kot-1"
    assert head.senses[0].number == "1.1"
    assert head.senses[0].topics == ("zoology",)
    etymology = head.etymology
    assert etymology is not None
    assert etymology.links == (Feature("kot", "kot#pl"),)
    # The phrase is no entry of its own, but it is not lost.
    assert [a.form for a in head.analyses] == ["", "bardziej kot"]
    assert [entry.form for entry, _ in pairs] == ["kot", "kota", "kotek"]
    form = pairs[1][0]
    assert [(f.name, f.value) for f in form.analyses[0].features] == [
        ("tag", "genitive"),
        ("sense_index", "1.1"),
        ("source", "declension"),
    ]
    relation, phrase_relation = head.relations
    assert (relation.source, relation.direction, relation.sense) == (
        "related",
        "symmetric",
        "1.1",
    )
    assert (phrase_relation.other, phrase_relation.relation) == (
        "bardziej kot",
        "inflection",
    )


def test_kaikki_phrase_headword_is_kept_without_a_form() -> None:
    """A headword of several words has a row, but it is no word."""
    data = {"word": "jak psu z gardła", "pos": "phrase", "senses": []}
    ((entry, _),) = kaikki_entries(data, None, ())
    assert entry.form == ""
    assert entry.analyses[0].form == "jak psu z gardła"


def test_observatory_keeps_senses_labels_and_notes() -> None:
    """The fields and labels of an entry reach the entry."""
    data = {
        "headword": "fanfik",
        "tags": [{"label": "Derywat prosty"}],
        "fields": [
            {"label": "Informacja słowotwórcza", "text": "od fanfic"},
            {"label": "Informacja o pochodzeniu jednostki", "text": "ang."},
        ],
        "senses": [
            {
                "tags": [{"label": "pot."}],
                "fields": [{"label": "Definicja", "text": "opowiadanie"}],
            }
        ],
    }
    (entry,) = uw_entries(data)
    assert entry.labels == ("Derywat prosty",)
    assert entry.fields == (Feature("Informacja słowotwórcza", "od fanfic"),)
    etymology = entry.etymology
    assert etymology is not None
    assert etymology.text == "ang."
    assert entry.senses[0].glosses == ("opowiadanie",)
    assert entry.senses[0].qualifiers == ("pot.",)


def test_wfn_keeps_the_nodes_of_homographs_apart() -> None:
    """Two nodes of one word keep their own ids and parents."""
    first, second = (
        next(
            wfn(
                Row(
                    {
                        "node_id": node,
                        "word": "zamek",
                        "parent_id": parent,
                        "parent_word": base,
                    }
                )
            )
        )
        for node, parent, base in (("1", "2", "zamykać"), ("3", "4", "zamek"))
    )
    assert first.node == Node("1", "2")
    assert second.node == Node("3", "4")
    assert first.links != second.links


def test_an_affix_without_examples_is_still_an_entry() -> None:
    """The affix has its own row with its variants and meaning."""
    row = {
        "prefix": "a",
        "variants": "an,ar",
        "meaning_en": "not",
        "meaning_pl": "-",
        "source_languages": "grc",
        "etymology_pl": "-",
        "examples": "-",
        "sources": "en",
    }
    ((entry, origin),) = affixes(
        [
            Row(
                row
                | {"source_file": "f", "source_table": "t", "source_row": "1"}
            )
        ],
        "prefix",
    )
    assert entry.form == ""
    affix_info = entry.affix_info
    assert affix_info is not None
    assert affix_info.variants == ("an", "ar")
    assert affix_info.meaning_pl == ""
    assert affix_info.examples == ()
    assert origin["source_field"] == "prefix"
