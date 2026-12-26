"""Relations of plWordNet as Stage 00b stores them."""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

PLWN_DC = "{https://globalwordnet.github.io/schemas/dc/}"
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
# The type "męskość", from a feminine name to a masculine one.
_MASCULINE = "other:plwn:3587"
REVERSED_RELATION_REASON = "reversed_relation"
ANTONYM_IN_SYNSET_REASON = "antonym_in_synset"
ANTONYM_ACROSS_POS_REASON = "antonym_across_parts_of_speech"
RELATION_WITH_IDENTIFIER_REASON = "relation_with_identifier"
DEFERRED_ENDPOINT_REASON = "deferred_endpoint"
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
# Thousands of ``also`` relations have no inverse. They are stored under
# this key, which has the ``relType`` of ``also``.
PLWN_ALSO = "also"
PLWN_ONE_WAY_ALSO = "also:one_way"
PLWN_SYMMETRIC_RELATIONS = frozenset(
    {
        PLWN_ALSO,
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


# Almost every identifier is a UUID that ends in one of these. It is
# stored as its first eight characters and the mark of the ending.
PLWN_ID_SUFFIXES: dict[str, str] = {
    "": "-aac4-11ed-aae5-0242ac130002",
    "+": "-aac5-11ed-aae5-0242ac130002",
}
_ID_HEAD = 8


def expand_id(cell: str, suffixes: Mapping[str, str]) -> str:
    """Return the identifier that ``shorten_id`` stored as ``cell``."""
    mark = cell[_ID_HEAD:]
    if len(cell) < _ID_HEAD or mark not in suffixes:
        return cell
    return f"{cell[:_ID_HEAD]}{suffixes[mark]}"


def shorten_id(node_id: str) -> str:
    """Return the short form of an identifier without its prefix."""
    cell = node_id
    for mark, suffix in PLWN_ID_SUFFIXES.items():
        if node_id[_ID_HEAD:] == suffix:
            cell = f"{node_id[:_ID_HEAD]}{mark}"
    if expand_id(cell, PLWN_ID_SUFFIXES) != node_id:
        msg = f"Ambiguous plWordNet identifier {node_id!r}"
        raise ValueError(msg)
    return cell


@dataclass(slots=True)
class PlwnNodes:
    """The senses or synsets by row, and their active relations."""

    # The 1-based row of each full identifier.
    rows: dict[str, int] = field(default_factory=dict)
    # Whether the row may be in a sample, and its sample key.
    sampling: list[tuple[bool, str]] = field(default_factory=list)
    # The source row, the relation key and the full target identifier.
    relations: list[tuple[int, str, str]] = field(default_factory=list)
    # The source row and the deferred cells of each other relation.
    deferred: list[tuple[int, tuple[str, ...]]] = field(default_factory=list)
    # The full identifiers of the nodes which left with their record.
    aside: set[str] = field(default_factory=set)

    def add(self, node_id: str, sampling: tuple[bool, str]) -> int:
        """Give the next row to a node and return the row."""
        row = len(self.rows) + 1
        self._check_new(node_id)
        self.rows[node_id] = row
        self.sampling.append(sampling)
        return row

    def add_aside(self, node_id: str) -> None:
        """Remember a node which has no row."""
        self._check_new(node_id)
        self.aside.add(node_id)

    def _check_new(self, node_id: str) -> None:
        if node_id in self.rows or node_id in self.aside:
            msg = f"Repeated plWordNet identifier {node_id!r}"
            raise ValueError(msg)


@dataclass(slots=True)
class PlwnState:
    """What the tables of plWordNet share until all rows are known."""

    types: dict[str, RelationType] = field(default_factory=dict)
    senses: PlwnNodes = field(default_factory=PlwnNodes)
    synsets: PlwnNodes = field(default_factory=PlwnNodes)
    # The entry row and the full synset identifier of each sense row.
    links: list[tuple[int, str]] = field(default_factory=list)
    # The headword, part of speech and synset of each sense, also of
    # the entries which left.
    all_senses: dict[str, tuple[str, str, str]] = field(default_factory=dict)
    entries_seen: int = 0
    # The part of speech of each synset, also of those which left.
    synset_pos: dict[str, str] = field(default_factory=dict)
    # Whether the listed conditions apply.
    listed: bool = False


def synset_parts_of_speech(
    links: Iterable[tuple[int, int]],
    entry_pos: list[str],
    ids: list[str],
    known: Mapping[int, str],
) -> list[str]:
    """Return the part of speech of the entries of each synset.

    ``links`` has the entry row and the synset row of each sense with a
    synset, ``ids`` the identifier of each synset and ``known`` the
    part of speech of the rows which have no sense.
    """
    found: list[str | None] = [
        known.get(row) for row in range(1, len(ids) + 1)
    ]
    for entry_row, synset_row in links:
        pos = entry_pos[entry_row - 1]
        if found[synset_row - 1] not in {None, pos}:
            msg = (
                f"Synset {ids[synset_row - 1]!r} has senses of the parts"
                f" of speech {found[synset_row - 1]!r} and {pos!r}"
            )
            raise ValueError(msg)
        found[synset_row - 1] = pos
    parts = [pos for pos in found if pos is not None]
    if len(parts) != len(ids):
        msg = f"Synset {ids[found.index(None)]!r} has no sense"
        raise ValueError(msg)
    return parts


def _wrong_sense_relation(
    state: PlwnState, source_id: str, relation: str, target_id: str
) -> str:
    """Return why a relation of two senses cannot be true, or ""."""
    source, source_pos, source_synset = state.all_senses[source_id]
    target, target_pos, target_synset = state.all_senses[target_id]
    if (
        relation == _MASCULINE
        and source.endswith("a")
        and not target.endswith("a")
    ):
        return REVERSED_RELATION_REASON
    if relation.startswith("anto_"):
        if source_synset == target_synset:
            return ANTONYM_IN_SYNSET_REASON
        if source_pos != target_pos:
            return ANTONYM_ACROSS_POS_REASON
    return ""


def _deferred_cells(
    kind: RelationType, source_id: str, target_id: str, reason: str
) -> tuple[str, ...]:
    """Return the deferred cells of a relation without a note."""
    relation = PlwnRelation(
        target_id,
        kind.rel_type,
        "",
        kind.dc_description,
        kind.dc_identifier,
        "",
        kind.dc_type,
    )
    return (source_id, *relation, reason)


def defer_wrong_sense_relations(state: PlwnState) -> None:
    """Move the sense relations which cannot be true to ``deferred``.

    It needs the synsets and parts of speech of all senses.
    """
    nodes = state.senses
    names = list(nodes.rows)
    kept: list[tuple[int, str, str]] = []
    for row, relation, target in nodes.relations:
        source_id = names[row - 1]
        # ``without_inverses`` refuses an unknown target.
        reason = (
            _wrong_sense_relation(state, source_id, relation, target)
            if target in state.all_senses
            else ""
        )
        if not reason:
            kept.append((row, relation, target))
            continue
        cells = _deferred_cells(
            state.types[relation], source_id, target, reason
        )
        nodes.deferred.append((row, cells))
    nodes.relations = kept


def defer_listed_relations(state: PlwnState) -> None:
    """Move aside the relations which the lists take or leave open.

    Relations of a listed type go, and those whose target left with its
    record. Both directions of a pair go at once, so the relations which
    stay keep their inverses.
    """
    for nodes in (state.senses, state.synsets):
        names = list(nodes.rows)
        kept: list[tuple[int, str, str]] = []
        for row, relation, target in nodes.relations:
            kind = state.types[relation]
            if state.listed and kind.dc_identifier:
                reason = RELATION_WITH_IDENTIFIER_REASON
            elif target in nodes.aside:
                reason = DEFERRED_ENDPOINT_REASON
            else:
                kept.append((row, relation, target))
                continue
            cells = _deferred_cells(kind, names[row - 1], target, reason)
            nodes.deferred.append((row, cells))
        nodes.relations = kept


def without_inverses(nodes: PlwnNodes) -> list[tuple[int, str, int]]:
    """Return ``(row, relation, target row)`` without inverses.

    A relation is left out only if ``with_inverses`` restores it, so
    every inverse must exist and the source order must be the order
    ``with_inverses`` sorts by.
    """
    names = list(nodes.rows)
    numbered: list[tuple[int, str, int]] = []
    previous: tuple[int, str, str, str] = (0, "", "", "")
    for row, relation, target in nodes.relations:
        name = names[row - 1]
        if target not in nodes.rows:
            msg = f"Relation {relation} of {name!r} to unknown {target!r}"
            raise ValueError(msg)
        order = (row, target, relation.partition(":")[0], relation)
        if order <= previous:
            msg = f"Repeated or unsorted relation {relation} of {name!r}"
            raise ValueError(msg)
        previous = order
        numbered.append((row, relation, nodes.rows[target]))
    known = set(numbered)
    kept: list[tuple[int, str, int]] = []
    for row, key, target_row in numbered:
        one_way = key == PLWN_ALSO and (
            row == target_row or (target_row, key, row) not in known
        )
        relation = PLWN_ONE_WAY_ALSO if one_way else key
        inverse = inverse_of(relation)
        symmetric = inverse == relation
        if inverse and (
            (target_row, inverse, row) not in known
            or (symmetric and row == target_row)
        ):
            msg = (
                f"Relation {relation} of {names[row - 1]!r} to"
                f" {names[target_row - 1]!r} has no inverse"
            )
            raise ValueError(msg)
        if relation.partition(":")[0] in PLWN_INVERSES or (
            symmetric and target_row < row
        ):
            continue
        kept.append((row, relation, target_row))
    return kept


def with_inverses(
    relations: Iterable[tuple[int, str, int]],
    types: Mapping[str, RelationType],
    ids: list[str],
) -> dict[int, list[tuple[str, str, str]]]:
    """Return ``(target, relType, relation)`` lists in source order.

    ``ids`` has the identifier of each row.
    """
    found: defaultdict[int, list[tuple[str, str, str]]] = defaultdict(list)
    for row, relation, target_row in relations:
        kind = types[relation]
        found[row].append((ids[target_row - 1], kind.rel_type, relation))
        if kind.inverse:
            found[target_row].append(
                (ids[row - 1], types[kind.inverse].rel_type, kind.inverse)
            )
    for items in found.values():
        items.sort()
    return dict(found)
