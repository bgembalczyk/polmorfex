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


class RelationType(NamedTuple):
    """The ``dc`` attributes shared by the relations of one number."""

    dc_type: str
    dc_identifier: str
    dc_description: str

    def attributes(self) -> dict[str, str]:
        """Return the attributes as the source writes them."""
        pairs = (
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
    def number(self) -> str:
        """Return the number of the type (``plwn:19``), or ""."""
        return self.dc_identifier or self.dc_type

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
        number = self.number
        if not number:
            if self.dc_description:
                msg = f"dc:description without dc:type: {self!r}"
                raise ValueError(msg)
            return ""
        found = RelationType(
            self.dc_type, self.dc_identifier, self.dc_description
        )
        known = types.setdefault(number, found)
        if known != found:
            msg = f"Conflicting dc attributes of {number!r}: {known} {found}"
            raise ValueError(msg)
        return number
