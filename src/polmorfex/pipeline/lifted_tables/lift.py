"""The ``Lift`` class of the ``lifted_tables`` stage."""

import json
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import TYPE_CHECKING, Any, ClassVar

from polmorfex.core.io import json_text, unescape
from polmorfex.core.source_registry import SourceRegistry
from polmorfex.pipeline.lifted_tables.constants import (
    DEPTHS_KEY,
    ESCAPED_KEY,
    FEATURES_KEY,
    LABEL_VALUES,
    LABELLED_KEY,
    LISTS_KEY,
    NULLABLE_KEY,
    OBJECTS_KEY,
    SEPARATOR,
)
from polmorfex.pipeline.lifted_tables.functions import is_present, part
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.lifted_tables.spread import (
    check_objects,
    pick,
    spread_features,
    spread_labelled,
    spread_object,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


@dataclass(frozen=True, slots=True)
class Lift:
    """The dropped columns and the lifted keys of one source."""

    registry: ClassVar[SourceRegistry[Lift]] = SourceRegistry("LIFTS", {})

    drop: frozenset[str] = frozenset()
    lists: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    objects: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    escaped: frozenset[str] = frozenset()
    skip: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    features: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    labelled: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Nested lists of objects (the children of the children of an
    # XML element), by the number of nesting levels.
    depths: dict[str, int] = field(default_factory=dict)
    # The lists whose objects may be missing (``null``).
    nullable: frozenset[str] = frozenset()
    # The lifts of the tables of a source, by the name of the table.
    tables: dict[str, Lift] = field(default_factory=dict)
    # Dropped columns which the rows still carry, as they were, for
    # the rules of Stage 00b; no table stores them.
    context: frozenset[str] = frozenset()

    @classmethod
    def of(cls, source: str, path: str = "") -> Lift:
        """Return the lift of the table at ``path`` of ``source``."""
        lift = cls.registry[source]
        return lift.tables.get(PurePath(path).stem, lift)

    def keys_of(self, name: str) -> tuple[str, ...] | None:
        """Return the keys lifted from the column ``name``, if any."""
        return (
            self.lists.get(name)
            or self.objects.get(name)
            or self.features.get(name)
            or self.labelled.get(name)
        )

    def leaves_of(self, name: str) -> list[str]:
        """Return the columns that ``name`` ends up as."""
        keys = self.keys_of(name)
        if keys is None:
            return [name]
        if name in self.labelled:
            skipped = self.skip.get(name, ())
            return [
                part(part(name, label), value)
                for label in keys
                for value in LABEL_VALUES
                if f"{label}{SEPARATOR}{value}" not in skipped
            ]
        return [
            leaf for key in keys for leaf in self.leaves_of(part(name, key))
        ]

    def columns_of(self, original: Sequence[str]) -> list[str]:
        """Return the columns of the table made from ``original``."""
        return [
            leaf
            for name in original
            if name not in self.drop
            for leaf in self.leaves_of(name)
        ]

    def json_columns_of(
        self, original: Sequence[str], json_columns: Sequence[str]
    ) -> list[str]:
        """Return the columns of the table whose cells are JSON."""
        lifted = (
            self.lists.keys()
            | self.objects.keys()
            | self.features.keys()
            | self.labelled.keys()
        )
        keep = {name for name in json_columns if name not in lifted}
        keep.update(
            leaf
            for name in original
            if name not in self.drop and self.keys_of(name)
            for leaf in self.leaves_of(name)
        )
        return [name for name in self.columns_of(original) if name in keep]

    def describe(self, original: Sequence[str]) -> dict[str, Any]:
        """Return the lifted columns of a table, for reading it."""
        original_set = set(original)
        found: dict[str, Any] = {
            LISTS_KEY: {
                k: v
                for k, v in self.lists.items()
                if is_present(k, original_set)
            },
            DEPTHS_KEY: {
                k: v
                for k, v in self.depths.items()
                if is_present(k, original_set)
            },
            NULLABLE_KEY: sorted(
                name
                for name in self.nullable
                if is_present(name, original_set)
            ),
            OBJECTS_KEY: {
                k: v
                for k, v in self.objects.items()
                if is_present(k, original_set)
            },
            FEATURES_KEY: {
                k: v
                for k, v in self.features.items()
                if is_present(k, original_set)
            },
            LABELLED_KEY: {
                k: v
                for k, v in self.labelled.items()
                if is_present(k, original_set)
            },
            ESCAPED_KEY: sorted(self.escaped & original_set),
        }
        return {key: value for key, value in found.items() if value}

    def split_cells(self, cells: Mapping[str, str]) -> Row:
        """Return the cells of a Stage 00a row as the columns of 00b."""
        row: Row = Row()
        for name, cell in cells.items():
            if name not in self.drop:
                self.spread(name, cell, row)
            elif name in self.context:
                row[name] = cell
        return row

    def spread_list(self, name: str, cell: str, row: dict[str, str]) -> None:
        """Spread the objects of a list column over its key columns."""
        keys = self.lists[name]
        if not cell:
            row.update({part(name, key): "" for key in keys})
            return
        objects = json.loads(cell)
        depth = self.depths.get(name, 1)
        allowed = {*keys, *self.skip.get(name, ())}
        check_objects(objects, allowed, depth, nullable=name in self.nullable)
        for key in keys:
            row[part(name, key)] = json_text(pick(objects, key, depth))

    def spread(
        self,
        name: str,
        cell: str,
        row: dict[str, str],
        *,
        nested: bool = False,
    ) -> None:
        """Put the cell of ``name`` in ``row``, lifting its keys.

        A ``nested`` object (itself a key of a lifted column) may be
        missing, which leaves its key columns empty.
        """
        found: dict[str, str] = {}
        if name in self.lists:
            self.spread_list(name, cell, found)
        elif name in self.labelled:
            skipped = self.skip.get(name, ())
            spread_labelled(name, cell, self.labelled[name], skipped, found)
        elif name in self.features:
            keys = self.features[name]
            if nested and not cell:
                found = dict.fromkeys((part(name, key) for key in keys), "")
            else:
                spread_features(name, cell, keys, found)
        elif name in self.objects:
            keys = self.objects[name]
            if nested and not cell:
                found = dict.fromkeys((part(name, key) for key in keys), "")
            else:
                text = unescape(cell) if name in self.escaped else cell
                skipped = self.skip.get(name, ())
                spread_object(name, text, keys, skipped, found)
        else:
            row[name] = cell
            return
        for column, value in found.items():
            self.spread(column, value, row, nested=True)
