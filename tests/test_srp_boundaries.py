"""Unit tests verifying I/O-free SRP boundaries (AUD-17)."""

from polmorfex.pipeline.inflectional_segmentation import (
    InflectionRules,
    classify_identity,
    classify_pair,
)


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
