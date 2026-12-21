"""Constants shared by the lexical readers."""

import re

from polmorfex.core.constants import (
    OBSERVATORIUM_SEE_ALSO_LABEL,
    OBSERVATORIUM_VARIANT_LABEL,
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
# Etymology templates naming the Polish base and formants of a word.
KAIKKI_AFFIXED = frozenset({"af", "affix", "surf"})
KAIKKI_BORROWED = frozenset({"bor", "bor+", "lbor", "ubor", "slbor"})
# ------------------------------------------------------------ plWordNet
PLWN_DC_TYPE = "{https://globalwordnet.github.io/schemas/dc/}type"
PLWN_POS = {"n": "N", "v": "V", "a": "J", "r": "R"}
# Artificial all-caps roots of the plWordNet taxonomy, not Polish words.
PLWN_SKIP = frozenset({"CZASOWNIK", "GERUNDIUM"})
# Sense relations mapped to Stage 02 relation names; symmetric
# ``derivation`` and aspect pairs belong to ``family``.
PLWN_SENSE_RELATIONS = {
    "diminutive": "derivation",
    "augmentative": "derivation",
    "feminine": "derivation",
    "young": "derivation",
    "derivation": "family",
    "similar": "family",
    "simple_aspect_pi": "family",
    "secondary_aspect_pi": "family",
    "anto_gradable": "antonym",
    "anto_simple": "antonym",
    "anto_converse": "antonym",
}
PLWN_DC_DESCRIPTION = (
    "{https://globalwordnet.github.io/schemas/dc/}description"
)
# Relations of plWordNet that read the same from either end.
PLWN_SYMMETRIC = frozenset(
    {
        "anto_gradable",
        "anto_simple",
        "anto_converse",
        "similar",
        "derivation",
        "eq_synonym",
        "also",
    }
)
PLWN_OTHER_FAMILY = frozenset({"plwn:3425", "plwn:3426", "plwn:3587"})
PLWN_HYPERNYM = frozenset({"hypernym", "instance_hypernym"})
# ``Pochodzenie ...`` tags of the UW observatory.
UW_ORIGINS = {
    "angielskie": "en",
    "francuskie": "fr",
    "japońskie": "ja",
    "niemieckie": "de",
    "włoskie": "it",
    "rosyjskie": "ru",
    "łacińskie": "la",
}
# Fields of the observatory naming other words, and their relation.
UW_LINKS = {
    OBSERVATORIUM_SEE_ALSO_LABEL: "see_also",
    OBSERVATORIUM_VARIANT_LABEL: "variant",
}
CROSS_REFERENCE = re.compile(r"\b(?:por|zob)\.(?: też)?")
# ----------------------------------------------------------- Polish WFN
WFN_MEMBER = "polish-wfn-0.5/polish-wfn.tsv"
WFN_PARENT = 4  # column of the node a word derives from
# ---------------------------------------- Lemma & parallel core sources
UPOS = {
    "NOUN": "N",
    "PROPN": "N",
    "ADJ": "J",
    "ADV": "R",
    "VERB": "V",
    "AUX": "V",
}
TEI_NS = "{http://www.tei-c.org/ns/1.0}"
KORBA_MORPH_SUFFIX = "ann_morphosyntax.xml"
