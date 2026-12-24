"""Constants shared by the lexical readers."""

import re

from polmorfex.core.constants import (
    SYMMETRIC_RELATIONS,
)

# --------------------------------------------------------------- Kaikki
# Affixes are kept as AffixInfo entries; signs are skipped.
KAIKKI_AFFIX_POS = frozenset({"prefix", "suffix", "interfix"})
KAIKKI_SKIPPED = frozenset({"punct", "symbol", "character"})
KAIKKI_POS = {
    "noun": "N",
    "name": "N",
    "adj": "J",
    "adv": "R",
    "verb": "V",
    "intj": "interj",
    "prep": "prep",
    "conj": "conj",
    "num": "num",
    "particle": "part",
}
# Wiktionary labels as the dictionary qualifiers of SGJP and PoliMorf.
KAIKKI_QUALIFIERS = {
    "colloquial": "pot.",
    "obsolete": "daw.",
    "archaic": "daw.",
    "dated": "przest.",
    "vulgar": "wulg.",
    "rare": "rzad.",
    "dialectal": "gwar.",
    "regional": "reg.",
    "historical": "hist.",
    "slang": "slang",
    "diminutive": "zdrobn.",
    "augmentative": "zgrub.",
    "derogatory": "pejor.",
    "pejorative": "pejor.",
    "literary": "książk.",
    "humorous": "żart.",
    "offensive": "obraź.",
    "neologism": "neol.",
}
# Rows of an inflection table that describe table metadata, not forms.
KAIKKI_TABLE_META = frozenset({"table-tags", "inflection-template", "class"})
KAIKKI_NOT_FORMS = KAIKKI_TABLE_META | {"romanization"}
KAIKKI_INFLECTION_TAGS = frozenset({"comparative", "superlative"})
KAIKKI_ASPECT_TAGS = frozenset(
    {
        "perfective",
        "imperfective",
        "frequentative",
        "determinate",
        "indeterminate",
    }
)
KAIKKI_DERIVATION_TAGS = (
    ("diminutive", "forms:diminutive"),
    ("augmentative", "forms:augmentative"),
    ("demonym", "forms:demonym"),
    ("feminine", "forms:feminine"),
    ("masculine", "forms:masculine"),
    ("adjective", "forms:adjective"),
    ("adverb", "forms:adverb"),
    ("derived", "forms:derived"),
)
KAIKKI_HISTORICAL_TAGS = frozenset(
    {"obsolete", "archaic", "dated", "Middle", "traditional"}
)
KAIKKI_REGIONAL_TAGS = frozenset({"dialectal", "regional", "Łowicz", "Poznań"})
KAIKKI_WORD_LISTS = ("derived", "related", "synonyms", "antonyms")
PL_LISTS = ("related", "synonyms", "antonyms", "hypernyms", "hyponyms")
# English Wiktionary also lists derivatives and variants.
EN_LISTS = (*PL_LISTS, "derived", "alt_of")
# Word lists naming a relation, and whether the listed word is the
# first of the pair.
KAIKKI_LISTS = {
    "related": ("family", False),
    "synonyms": ("synonym", False),
    "antonyms": ("antonym", False),
    "hypernyms": ("hypernym", False),
    "hyponyms": ("hypernym", True),
    "derived": ("derivation", True),
    "alt_of": ("variant", False),
}
# Relations that read the same from either word. Kaikki never reports
# ``see_also``, so its symmetric set is the shared one without it.
KAIKKI_SYMMETRIC = SYMMETRIC_RELATIONS - {"see_also"}
# The lists of templates, and what they are templates of.
KAIKKI_TEMPLATES = {
    "head_templates": "head",
    "inflection_templates": "inflection",
    "etymology_templates": "etymology",
}
KAIKKI_INFLECTION = frozenset({"declension", "conjugation", "inflection"})
# An etymology link is a ``[label, url]`` pair.
KAIKKI_LINK_PARTS = 2
# An etymology template needs its language code and at least one part.
KAIKKI_MIN_ETY_PARTS = 2
# Etymology templates naming the Polish base and formants of a word.
KAIKKI_AFFIXED = frozenset({"af", "affix", "surf"})
KAIKKI_BORROWED = frozenset({"bor", "bor+", "lbor", "ubor", "slbor"})
# ------------------------------------------------------------ plWordNet
# Artificial all-caps roots of the plWordNet taxonomy, not Polish words.
# Sense relations mapped to Stage 02 relation names; symmetric
# ``derivation`` and aspect pairs belong to ``family``.
# Relations of plWordNet that read the same from either end.
# ``Pochodzenie ...`` tags of the UW observatory.
# Fields of the observatory naming other words, and their relation.
CROSS_REFERENCE = re.compile(r"\b(?:por|zob)\.(?: też)?")
# ----------------------------------------------------------- Polish WFN
# ---------------------------------------- Lemma & parallel core sources
UPOS = {
    "NOUN": "N",
    "PROPN": "N",
    "ADJ": "J",
    "ADV": "R",
    "VERB": "V",
    "AUX": "V",
}

__all__ = [
    "CROSS_REFERENCE",
    "EN_LISTS",
    "KAIKKI_AFFIXED",
    "KAIKKI_AFFIX_POS",
    "KAIKKI_ASPECT_TAGS",
    "KAIKKI_BORROWED",
    "KAIKKI_DERIVATION_TAGS",
    "KAIKKI_HISTORICAL_TAGS",
    "KAIKKI_INFLECTION",
    "KAIKKI_INFLECTION_TAGS",
    "KAIKKI_LINK_PARTS",
    "KAIKKI_LISTS",
    "KAIKKI_MIN_ETY_PARTS",
    "KAIKKI_NOT_FORMS",
    "KAIKKI_POS",
    "KAIKKI_QUALIFIERS",
    "KAIKKI_REGIONAL_TAGS",
    "KAIKKI_SKIPPED",
    "KAIKKI_SYMMETRIC",
    "KAIKKI_TABLE_META",
    "KAIKKI_TEMPLATES",
    "KAIKKI_WORD_LISTS",
    "PL_LISTS",
    "UPOS",
]
