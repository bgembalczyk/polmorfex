"""Values of ``wiktionary_suffixes`` broken by the Wiktionary import.

``suffixes.tsv`` is frozen, so each value is listed as it stands in the
table, after ``CORRECTIONS``. Nothing is repaired; the values go to
``deferred``.
"""

from polmorfex.pipeline.item_deferral import BrokenItem, ItemDeferralSpec

# What is left of a template.
TEMPLATE_RESIDUE = "template_residue"
# Only the name of a language, without the word it gave.
LANGUAGE_NAME_ONLY = "language_name_only"
TRUNCATED_ETYMOLOGY = "truncated_etymology"
# A pointer to another entry instead of a value.
CROSS_REFERENCE = "cross_reference"
# A form of another word, without the suffix.
WRONG_EXAMPLE = "wrong_example"

BROKEN_ITEMS = ItemDeferralSpec(
    key_column="suffix",
    items=tuple(
        BrokenItem(suffix, column, value, reason)
        for column, reason, suffix, value in (
            (
                "etymology_pl",
                TEMPLATE_RESIDUE,
                "arium",
                "łac -ārius -āri!um, ~ī",
            ),
            (
                "etymology_pl",
                TEMPLATE_RESIDUE,
                "alny",
                "pol -al -ny; łac -ālis, ~e + pol -ny",
            ),
            ("etymology_pl", LANGUAGE_NAME_ONLY, "ant", "łac"),
            ("etymology_pl", LANGUAGE_NAME_ONLY, "cki", "staropolski"),
            ("etymology_pl", LANGUAGE_NAME_ONLY, "gnozja", "gr"),
            ("etymology_pl", LANGUAGE_NAME_ONLY, "izm", "gr, łac"),
            (
                "etymology_pl",
                TRUNCATED_ETYMOLOGY,
                "owicz",
                (
                    "< (1.2) od XVIII wieku starop -owic, zmiana pod wpływem "
                    "ruskim"
                ),
            ),
            ("etymology_pl", CROSS_REFERENCE, "fobia", "zob fobia"),
            ("etymology_pl", CROSS_REFERENCE, "terapia", "zob terapia"),
            ("etymology_pl", CROSS_REFERENCE, "yna", "zob -ina"),
            ("meaning_pl", CROSS_REFERENCE, "yk", "zob -ik"),
            ("meaning_pl", CROSS_REFERENCE, "ysko", "zob -isko"),
            ("meaning_pl", CROSS_REFERENCE, "yzm", "zob -izm"),
            ("meaning_pl", CROSS_REFERENCE, "yna", "zob -ina#pl -ina"),
            ("examples", WRONG_EXAMPLE, "ż", "pomoże"),
            ("examples", WRONG_EXAMPLE, "że", "pomoże"),
        )
    ),
    separators={"meaning_pl": "; ", "examples": ","},
)
