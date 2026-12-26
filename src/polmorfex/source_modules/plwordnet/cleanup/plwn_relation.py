"""One relation of plWordNet as Stage 00b stores it."""

from typing import TYPE_CHECKING, NamedTuple

from polmorfex.source_modules.plwordnet.cleanup.constants import (
    ANY_INVERSE,
    PLWN_NOTE_PREFIX,
    PLWN_SYMMETRIC_RELATIONS,
)
from polmorfex.source_modules.plwordnet.cleanup.relation_type import (
    RelationType,
)

if TYPE_CHECKING:
    from collections.abc import Iterable


def inverse_of(relation: str) -> str:
    """Return the key of the inverse relation, or "" if it has none."""
    if relation in PLWN_SYMMETRIC_RELATIONS:
        return relation
    rel_type, separator, number = relation.partition(":")
    inverse = ANY_INVERSE.get(rel_type)
    return f"{inverse}{separator}{number}" if inverse else ""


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
