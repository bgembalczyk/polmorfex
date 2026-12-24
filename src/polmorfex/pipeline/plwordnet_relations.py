"""Relations of plWordNet as Stage 00b stores them."""

from typing import TYPE_CHECKING, NamedTuple

from polmorfex.pipeline.lifted_tables.constants import PLWN_DC

if TYPE_CHECKING:
    from collections.abc import Iterable

PLWN_DC_TYPE_KEY = f"{PLWN_DC}type"
PLWN_DC_DESC_KEY = f"{PLWN_DC}description"
PLWN_DC_ID_KEY = f"{PLWN_DC}identifier"
PLWN_DC_REL_KEY = f"{PLWN_DC}relation"
# The attributes of a relation, in the order of ``PlwnRelation``.
PLWN_RELATION_KEYS: tuple[str, ...] = (
    "target",
    "relType",
    "note",
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_REL_KEY,
    PLWN_DC_TYPE_KEY,
)
PLWN_NOTE_PREFIX = "Export compatibility: "
# Relation types whose every relation has an inverse of the other type,
# with the same number.
PLWN_INVERSES: dict[str, str] = {
    "hyponym": "hypernym",
    "instance_hyponym": "instance_hypernym",
    "holonym": "meronym",
    "holo_member": "mero_member",
    "holo_part": "mero_part",
    "holo_substance": "mero_substance",
    "holo_location": "mero_location",
    "holo_portion": "mero_portion",
    "involved": "role",
    "involved_agent": "agent",
    "involved_patient": "patient",
    "involved_instrument": "instrument",
    "involved_location": "location",
    "involved_result": "result",
    "state_of": "be_in_state",
    "is_caused_by": "causes",
    "simple_aspect_ip": "simple_aspect_pi",
    "secondary_aspect_ip": "secondary_aspect_pi",
    "has_diminutive": "diminutive",
    "has_augmentative": "augmentative",
    "has_feminine": "feminine",
    "has_young": "young",
}
_ANY_INVERSE = PLWN_INVERSES | {
    kept: dropped for dropped, kept in PLWN_INVERSES.items()
}
# ``also`` is not here: thousands of its relations have no inverse.
PLWN_SYMMETRIC_RELATIONS = frozenset(
    {
        "eq_synonym",
        "attribute",
        "derivation",
        "similar",
        "anto_gradable",
        "anto_simple",
        "anto_converse",
        "other:plwn:19",
        "other:plwn:3492",
        "other:plwn:3493",
        "other:plwn:3494",
    }
)


def inverse_of(relation: str) -> str:
    """Return the key of the inverse relation, or "" if it has none."""
    if relation in PLWN_SYMMETRIC_RELATIONS:
        return relation
    rel_type, separator, number = relation.partition(":")
    inverse = _ANY_INVERSE.get(rel_type)
    return f"{inverse}{separator}{number}" if inverse else ""


class RelationType(NamedTuple):
    """The attributes shared by the relations of one key."""

    rel_type: str
    dc_type: str
    dc_identifier: str
    dc_description: str
    inverse: str

    def attributes(self) -> dict[str, str]:
        """Return the attributes as the source writes them."""
        pairs = (
            ("relType", self.rel_type),
            (PLWN_DC_DESC_KEY, self.dc_description),
            (PLWN_DC_ID_KEY, self.dc_identifier),
            (PLWN_DC_TYPE_KEY, self.dc_type),
        )
        return {key: value for key, value in pairs if value}


class PlwnRelation(NamedTuple):
    """One relation of a sense or synset; "" is a missing attribute."""

    target: str
    rel_type: str
    note: str
    dc_description: str
    dc_identifier: str
    dc_relation: str
    dc_type: str

    @classmethod
    def of(cls, values: Iterable[str | None], source: str) -> PlwnRelation:
        """Build a relation of ``source`` from its attribute values."""
        cells = tuple(values)
        if "" in cells:
            msg = f"Empty relation attribute in {source!r}: {cells!r}"
            raise ValueError(msg)
        relation = cls(*(cell or "" for cell in cells))
        if not relation.target or not relation.rel_type:
            msg = f"Relation without target or relType in {source!r}"
            raise ValueError(msg)
        return relation

    @property
    def key(self) -> str:
        """Return the ``relType`` and the number: ``other:plwn:19``."""
        number = self.dc_identifier or self.dc_type
        return f"{self.rel_type}:{number}" if number else self.rel_type

    def is_deferred(self, source: str) -> bool:
        """Return whether a note marks the relation as not exported.

        Exactly the relations with a note have ``dc:relation``, and
        their ``relType`` is ``other``.
        """
        if not self.note and not self.dc_relation:
            return False
        if (
            not self.note.startswith(PLWN_NOTE_PREFIX)
            or not self.dc_relation
            or self.rel_type != "other"
        ):
            msg = f"Unexpected relation note in {source!r}: {self!r}"
            raise ValueError(msg)
        return True

    def record_type(self, types: dict[str, RelationType]) -> str:
        """Add the type of the relation to ``types``; return its key."""
        if self.dc_description and not self.dc_type:
            msg = f"dc:description without dc:type: {self!r}"
            raise ValueError(msg)
        key = self.key
        found = RelationType(
            self.rel_type,
            self.dc_type,
            self.dc_identifier,
            self.dc_description,
            inverse_of(key),
        )
        known = types.setdefault(key, found)
        if known != found:
            msg = f"Conflicting attributes of {key!r}: {known} {found}"
            raise ValueError(msg)
        return key
