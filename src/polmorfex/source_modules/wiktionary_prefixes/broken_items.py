"""Values of ``wiktionary_prefixes`` broken by the Wiktionary import.

``prefixes.tsv`` is frozen, so each value is listed as it stands in the
table. Nothing is repaired; the values go to ``deferred``.
"""

from polmorfex.pipeline.item_deferral import BrokenItem, ItemDeferralSpec

# The import lost the exponent: 10⁶ became ``106``.
LOST_EXPONENT = "lost_exponent"
# What is left of a template which links to Wikipedia.
TEMPLATE_RESIDUE = "template_residue"
# Etymologies of several senses glued without a separator.
MERGED_ETYMOLOGIES = "merged_etymologies"
# A base word which starts like a variant of the prefix.
EXAMPLE_WITHOUT_AFFIX = "example_without_affix"
MISSPELLED_EXAMPLE = "misspelled_example"
LANGUAGE_NAME_ONLY = "language_name_only"
TRUNCATED_ETYMOLOGY = "truncated_etymology"
# A pointer to another entry or place instead of a meaning.
CROSS_REFERENCE = "cross_reference"

MEANINGS = tuple(
    BrokenItem(prefix, "meaning_pl", value, reason)
    for prefix, value, reason in (
        (
            "atto",
            (
                "pierwszy człon wyrazów złożonych oznaczających jednostki "
                "miary trylion (10-18) razy mniejsze od podstawowych"
            ),
            LOST_EXPONENT,
        ),
        ("atto", "wikipedia atto", TEMPLATE_RESIDUE),
        ("hekto", "wikipedia hekto", TEMPLATE_RESIDUE),
        ("kilo", "wikipedia kilo", TEMPLATE_RESIDUE),
        (
            "mega",
            "fiz przedrostek układu SI oznaczający 106",
            LOST_EXPONENT,
        ),
        ("mega", "inform przedrostek oznaczający 220", LOST_EXPONENT),
        (
            "zetta",
            (
                "fiz pierwszy człon wyrazów złożonych oznaczających jednostki "
                "miary 1021 razy większe od podstawowych"
            ),
            LOST_EXPONENT,
        ),
        ("zetta", "wikipedia zetta", TEMPLATE_RESIDUE),
        ("multi", "zob wielo-", CROSS_REFERENCE),
        ("na", "zob. przykłady", CROSS_REFERENCE),
    )
)

BROKEN_ETYMOLOGIES = tuple(
    BrokenItem(prefix, "etymology_pl", value, reason)
    for prefix, value, reason in (
        ("de", "łac", LANGUAGE_NAME_ONLY),
        (
            "owo",
            "łac ovum ōv|um, ~ī → jajo; dublet pol jajo",
            TEMPLATE_RESIDUE,
        ),
        ("geronto", "gr γέρων > D γέροντος → starzec", TRUNCATED_ETYMOLOGY),
    )
)

ETYMOLOGIES = tuple(
    BrokenItem(prefix, "etymology_pl", value, MERGED_ETYMOLOGIES)
    for prefix, value in (
        (
            "auto",
            (
                "(1.1,3) gr αὐτός (autós) → sam niem Auto z franc Auto jako "
                "skrót z franc Automobil"
            ),
        ),
        (
            "cyber",
            (
                "pol cybernetyka < gr κυβερνητικός → dobrze sterujący, "
                "pilotujący < gr κυβερνάω → sterować łódź pol "
                "cyberprzestrzeń, wtórnie od pol cybernetyka"
            ),
        ),
        (
            "foto",
            "gr φωτο- < gr φῶς, φωτός → światło skr od pol fotografia",
        ),
        ("homo", "gr ὁμο- < gr ὁμός pol homoseksualizm"),
        ("poli", "gr πολύς → liczny pol polimer < gr πολύς"),
    )
)

EXAMPLES = (
    BrokenItem("z", "examples", "szokować", EXAMPLE_WITHOUT_AFFIX),
    BrokenItem("z", "examples", "sypać", EXAMPLE_WITHOUT_AFFIX),
    BrokenItem("heksa", "examples", "heksamtr", MISSPELLED_EXAMPLE),
)

BROKEN_ITEMS = ItemDeferralSpec(
    key_column="prefix",
    items=(*MEANINGS, *ETYMOLOGIES, *BROKEN_ETYMOLOGIES, *EXAMPLES),
    separators={"meaning_pl": "; ", "examples": ","},
)
