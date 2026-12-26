"""Constants of the plWordNet reader."""

import re

from polmorfex.source_modules.plwordnet.cleanup.plwordnet_relations import (
    PLWN_DC,
)

PLWN_DC_TYPE = f"{PLWN_DC}type"


PLWN_POS = {"n": "N", "v": "V", "a": "J", "r": "R"}


# A headword which names a class of synsets, not a word. ``_`` also
# separates words.
PLWN_SKIP = re.compile(
    r"^(?:GERUNDIUM|CZASOWNIK|ZACZĄĆ)(?![^\W_])"
    r"|(?<![^\W_])(?:WYPADEK|DZIAŁANIE|DZIAŁANIA|PROCES|AKT|ZDARZENIE"
    r"|CZYNNOŚĆ|STAN)(?![^\W_])"
)


# The attributes of the elements of plWordNet, as the names of the
# keys of the JSON: a sense, and a relation of a sense or of a synset.
PLWN_SENSE_ATTRIBUTES = ("id", "synset")
PLWN_RELATION_ATTRIBUTES = (
    "target",
    "relType",
    "note",
    f"{PLWN_DC}description",
    f"{PLWN_DC}identifier",
    f"{PLWN_DC}relation",
    f"{PLWN_DC}type",
)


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


PLWN_DC_DESCRIPTION = f"{PLWN_DC}description"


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

__all__ = [
    "PLWN_DC_DESCRIPTION",
    "PLWN_DC_TYPE",
    "PLWN_HYPERNYM",
    "PLWN_OTHER_FAMILY",
    "PLWN_POS",
    "PLWN_RELATION_ATTRIBUTES",
    "PLWN_SENSE_ATTRIBUTES",
    "PLWN_SENSE_RELATIONS",
    "PLWN_SKIP",
    "PLWN_SYMMETRIC",
]
