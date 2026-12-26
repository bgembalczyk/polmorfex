"""Functions shared by the plWordNet cleanup code."""

from collections import defaultdict
from typing import TYPE_CHECKING

from polmorfex.core.io import SampledTsvWriter
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    ANY_INVERSE,
    ID_HEAD,
    PLWN_ALSO,
    PLWN_ID_SUFFIXES,
    PLWN_INVERSES,
    PLWN_ONE_WAY_ALSO,
    PLWN_SYMMETRIC_RELATIONS,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from contextlib import ExitStack
    from pathlib import Path
    from typing import Any

    from polmorfex.source_modules.plwordnet.cleanup.plwn_nodes import PlwnNodes
    from polmorfex.source_modules.plwordnet.cleanup.relation_type import (
        RelationType,
    )


def inverse_of(relation: str) -> str:
    """Return the key of the inverse relation, or "" if it has none."""
    if relation in PLWN_SYMMETRIC_RELATIONS:
        return relation
    rel_type, separator, number = relation.partition(":")
    inverse = ANY_INVERSE.get(rel_type)
    return f"{inverse}{separator}{number}" if inverse else ""


def expand_id(cell: str, suffixes: Mapping[str, str]) -> str:
    """Return the identifier that ``shorten_id`` stored as ``cell``."""
    mark = cell[ID_HEAD:]
    if len(cell) < ID_HEAD or mark not in suffixes:
        return cell
    return f"{cell[:ID_HEAD]}{suffixes[mark]}"


def shorten_id(node_id: str) -> str:
    """Return the short form of an identifier without its prefix."""
    cell = node_id
    for mark, suffix in PLWN_ID_SUFFIXES.items():
        if node_id[ID_HEAD:] == suffix:
            cell = f"{node_id[:ID_HEAD]}{mark}"
    if expand_id(cell, PLWN_ID_SUFFIXES) != node_id:
        msg = f"Ambiguous plWordNet identifier {node_id!r}"
        raise ValueError(msg)
    return cell


def synset_parts_of_speech(
    links: Iterable[tuple[int, int]], entry_pos: list[str], ids: list[str]
) -> list[str]:
    """Return the part of speech of the entries of each synset.

    ``links`` has the entry row and the synset row of each sense, and
    ``ids`` the identifier of each synset.
    """
    found: list[str | None] = [None] * len(ids)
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


def strip_prefix(value: str, prefix: str, label: str) -> str:
    """Strip expected ``prefix`` from ``value`` or raise."""
    if not value.startswith(prefix):
        msg = f"Expected {label} with prefix {prefix!r}, got {value!r}"
        raise ValueError(msg)
    return value.removeprefix(prefix)


def open_sampled_tsv(
    stack: ExitStack, target: Path, columns: tuple[str, ...]
) -> SampledTsvWriter:
    """Open a ``SampledTsvWriter`` for a plWordNet companion TSV."""
    return SampledTsvWriter(
        stack,
        (target, target.with_name(f"sample_{target.name}")),
        list(columns),
    )


def file_meta(
    root: Path, writer: SampledTsvWriter, columns: tuple[str, ...]
) -> dict[str, Any]:
    """Build SUMMARY metadata for one companion table file."""
    meta: dict[str, Any] = writer.summary(root)
    meta["columns"] = list(columns)
    meta["json_columns"] = []
    return meta
