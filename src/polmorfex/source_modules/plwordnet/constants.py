"""Constants of the plWordNet source."""

from polmorfex.pipeline.plwordnet_relations import PLWN_DC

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


__all__ = [
    "PLWN_RELATION_ATTRIBUTES",
    "PLWN_SENSE_ATTRIBUTES",
]
