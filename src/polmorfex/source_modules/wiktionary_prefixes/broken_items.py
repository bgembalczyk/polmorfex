"""Values of ``wiktionary_prefixes`` broken by the Wiktionary import.

``prefixes.tsv`` is frozen, so each value is listed as it stands in the
table. Nothing is repaired; the values go to ``deferred``.
"""

from polmorfex.pipeline.item_deferral import BrokenItem, ItemDeferralSpec

# The import lost the exponent: 10⁶ became ``106``.
_LOST_EXPONENT = "lost_exponent"
# What is left of a template which links to Wikipedia.
_TEMPLATE_RESIDUE = "template_residue"
# Etymologies of several senses glued without a separator.
_MERGED_ETYMOLOGIES = "merged_etymologies"
# A base word which starts like a variant of the prefix.
_EXAMPLE_WITHOUT_AFFIX = "example_without_affix"
_MISSPELLED_EXAMPLE = "misspelled_example"
_LANGUAGE_NAME_ONLY = "language_name_only"
_TRUNCATED_ETYMOLOGY = "truncated_etymology"
# A pointer to another entry or place instead of a meaning.
_CROSS_REFERENCE = "cross_reference"

_MEANINGS = tuple(
    BrokenItem(prefix, "meaning_pl", value, reason)
    for prefix, value, reason in (
        (
            "atto",
            (
                "pierwszy człon wyrazów złożonych oznaczających jednostki "
                "miary trylion (10-18) razy mniejsze od podstawowych"
            ),
            _LOST_EXPONENT,
        ),
        ("atto", "wikipedia atto", _TEMPLATE_RESIDUE),
        ("hekto", "wikipedia hekto", _TEMPLATE_RESIDUE),
        ("kilo", "wikipedia kilo", _TEMPLATE_RESIDUE),
        (
            "mega",
            "fiz przedrostek układu SI oznaczający 106",
            _LOST_EXPONENT,
        ),
        ("mega", "inform przedrostek oznaczający 220", _LOST_EXPONENT),
        (
            "zetta",
            (
                "fiz pierwszy człon wyrazów złożonych oznaczających jednostki "
                "miary 1021 razy większe od podstawowych"
            ),
            _LOST_EXPONENT,
        ),
        ("zetta", "wikipedia zetta", _TEMPLATE_RESIDUE),
        ("multi", "zob wielo-", _CROSS_REFERENCE),
        ("na", "zob. przykłady", _CROSS_REFERENCE),
    )
)

_BROKEN_ETYMOLOGIES = tuple(
    BrokenItem(prefix, "etymology_pl", value, reason)
    for prefix, value, reason in (
        ("de", "łac", _LANGUAGE_NAME_ONLY),
        (
            "owo",
            "łac ovum ōv|um, ~ī → jajo; dublet pol jajo",
            _TEMPLATE_RESIDUE,
        ),
        ("geronto", "gr γέρων > D γέροντος → starzec", _TRUNCATED_ETYMOLOGY),
    )
)

_ETYMOLOGIES = tuple(
    BrokenItem(prefix, "etymology_pl", value, _MERGED_ETYMOLOGIES)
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

_EXAMPLES = (
    BrokenItem("z", "examples", "szokować", _EXAMPLE_WITHOUT_AFFIX),
    BrokenItem("z", "examples", "sypać", _EXAMPLE_WITHOUT_AFFIX),
    BrokenItem("heksa", "examples", "heksamtr", _MISSPELLED_EXAMPLE),
)

BROKEN_ITEMS = ItemDeferralSpec(
    key_column="prefix",
    items=(*_MEANINGS, *_ETYMOLOGIES, *_BROKEN_ETYMOLOGIES, *_EXAMPLES),
    separators={"meaning_pl": "; ", "examples": ","},
)
