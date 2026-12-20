"""Tests of what Stage 00c keeps of corpora and dictionaries."""

import json

from polmorfex.pipeline.normalized_words.adapters import (
    ccpl,
    nkjp,
    unisegments,
)
from polmorfex.readers.lexical import TabReader


def test_dictionary_keeps_source_values_that_normalizing_loses() -> None:
    """``a,b`` is not ``a|b`` and ``nazwa_pospolita`` is not nothing."""
    entry = TabReader.parse_entry(
        ["kot", "kot:s1", "subst:sg:nom:m2", "nazwa_pospolita", "daw.,pot."]
    )
    assert entry.qualifiers == "daw.|pot."
    assert entry.source_qualifiers == "daw.,pot."
    assert entry.source_category == "nazwa_pospolita"
    plain = TabReader.parse_entry(
        ["kot", "kot", "subst:sg:nom:m2", "", "pot."]
    )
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
    (entry,) = nkjp(row)
    (analysis,) = entry.analyses
    assert (analysis.pos, analysis.coarse_pos) == ("subst", "N")
    assert analysis.tag == "subst:pl:acc:n:pt"
    assert entry.context is not None
    assert (entry.context.sentence, entry.context.position) == (7, 2)
    assert entry.context.no_space_before is True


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
    ((entry, _),) = ccpl([row])
    assert [(a.lemma, a.tag) for a in entry.analyses] == [
        ("mama", "subst:sg:nom:f"),
        ("mamić", "fin:sg:ter"),
    ]
    assert entry.lemma == "mama"
    assert entry.context is not None
    assert entry.context.no_space_after is False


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
    (entry,) = unisegments(row)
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
