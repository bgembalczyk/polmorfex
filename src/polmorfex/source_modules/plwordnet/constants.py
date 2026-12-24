"""Constants of the plWordNet reader."""

PLWN_DC_TYPE = "{https://globalwordnet.github.io/schemas/dc/}type"


PLWN_POS = {"n": "N", "v": "V", "a": "J", "r": "R"}


PLWN_SKIP = frozenset({"CZASOWNIK", "GERUNDIUM"})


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
    "PLWN_SENSE_RELATIONS",
    "PLWN_SKIP",
    "PLWN_SYMMETRIC",
]
