"""Unit tests verifying I/O-free SRP boundaries (AUD-17)."""

from polmorfex.pipeline.inflectional_segmentation import (
    InflectionRules,
    classify_identity,
    classify_pair,
)
from polmorfex.pipeline.morph_inventory import merge_word_streams
from polmorfex.pipeline.morph_stats import MorphPiece, WordRecord


def test_classify_pair_without_io() -> None:
    """Pair classification covers all outcomes without touching disk."""
    rules = InflectionRules(
        stems_by_lemma={
            "a": "a",
            "kot": "kot",
            "robić": "rob",
            "abs": "abs",
            "http": "http",
            "dwu": "dwu",
        },
        prefixes=("nie",),
        cond_clitics=("by",),
        person_clitics=("m",),
        verb_buckets={
            "robić": {
                ("praet", "ter", "sg", "m1"): {"robił"},
                ("cond", "ter", "sg", "m1"): {"robiłby"},
                ("cond", "pri_sec", "sg", "m1"): {"robiłbym"},
            }
        },
    )

    short = classify_pair(("a", "a"), rules, min_stem_length=2)
    assert short.kind == "short_stem"

    alt = classify_pair(("psie", "kot"), rules, min_stem_length=2)
    assert alt.kind == "stem_alternation"

    url = classify_pair(
        ("http://example.org", "http"), rules, min_stem_length=2
    )
    assert url.kind == "url"

    non_alpha = classify_pair(("dwu-1", "dwu"), rules, min_stem_length=2)
    assert non_alpha.kind == "non_alpha"

    sep = classify_pair(("abs-em", "abs"), rules, min_stem_length=2)
    assert sep.kind == "segmented"
    assert (sep.stem, sep.separator, sep.ending) == ("abs", "-", "em")

    clitic = classify_pair(("robiłbym", "robić"), rules, min_stem_length=2)
    assert clitic.kind == "segmented"
    assert (clitic.stem, clitic.ending, clitic.clitics) == (
        "rob",
        "ił",
        ("by", "m"),
    )

    prefixed = classify_pair(("niekota", "kot"), rules, min_stem_length=2)
    assert prefixed.kind == "segmented"
    assert (prefixed.prefix, prefixed.stem, prefixed.ending) == (
        "nie",
        "kot",
        "a",
    )


def test_classify_identity_without_io() -> None:
    """Classify adverbs and uninflected words without I/O."""
    rules = InflectionRules(
        stems_by_lemma={"szybki": "szybk"},
        prefixes=("nie",),
        base_cuts={"szybki": {4}},
    )
    adj_by_stem = {"szybk": "szybki"}

    adv = classify_identity(
        "nieszybko",
        "R",
        adj_by_stem,
        rules,
        min_adverb_stem_length=3,
    )
    assert adv.kind == "adverb"
    assert (adv.base_adj, adv.prefix, adv.stem, adv.suffix) == (
        "szybki",
        "nie",
        "szybk",
        "o",
    )
    assert adv.propagated == "nie+szyb+k+o"

    uninfl = classify_identity(
        "teraz",
        "R",
        adj_by_stem,
        rules,
        min_adverb_stem_length=3,
    )
    assert uninfl.kind == "uninflected"
    assert uninfl.pos == "R"


def test_merge_word_streams_without_io() -> None:
    """Stage 04 stream merging orders records without touching disk."""
    rec_b = WordRecord(
        word="b",
        base_lemma="b",
        pieces=(MorphPiece(morph="b", role="stem"),),
        analysis_source="03d_uninflected",
        is_citation=True,
        pos="N",
        source_mask=1,
    )
    rec_a = WordRecord(
        word="a",
        base_lemma="a",
        pieces=(MorphPiece(morph="a", role="stem"),),
        analysis_source="03d_uninflected",
        is_citation=True,
        pos="N",
        source_mask=1,
    )
    merged = list(merge_word_streams([iter([rec_b]), iter([rec_a])]))
    assert [r.word for r in merged] == ["a", "b"]
