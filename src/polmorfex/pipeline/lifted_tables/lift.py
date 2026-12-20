"""The ``Lift`` class of the ``lifted_tables`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.lifted_tables.constants import (
    ESCAPED_KEY,
    FEATURES_KEY,
    LABEL_VALUES,
    LABELLED_KEY,
    LISTS_KEY,
    OBJECTS_KEY,
    SEPARATOR,
)
from polmorfex.pipeline.lifted_tables.functions import part, unescape
from polmorfex.pipeline.lifted_tables.spread import (
    spread_features,
    spread_labelled,
    spread_list,
    spread_object,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.types import Keys


@dataclass(frozen=True, slots=True)
class Lift:
    """The dropped columns and the lifted keys of one source."""

    drop: frozenset[str] = frozenset()
    lists: Keys = field(default_factory=dict)
    objects: Keys = field(default_factory=dict)
    escaped: frozenset[str] = frozenset()
    skip: Keys = field(default_factory=dict)
    features: Keys = field(default_factory=dict)
    labelled: Keys = field(default_factory=dict)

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
        """Return the lifted columns of a table, for Stage 00c."""

        def present(name: str) -> bool:
            return name.partition(SEPARATOR)[0] in original

        found: dict[str, Any] = {
            LISTS_KEY: {k: v for k, v in self.lists.items() if present(k)},
            OBJECTS_KEY: {k: v for k, v in self.objects.items() if present(k)},
            FEATURES_KEY: {
                k: v for k, v in self.features.items() if present(k)
            },
            LABELLED_KEY: {
                k: v for k, v in self.labelled.items() if present(k)
            },
            ESCAPED_KEY: sorted(self.escaped & set(original)),
        }
        return {key: value for key, value in found.items() if value}

    def split_cells(self, cells: dict[str, str]) -> dict[str, str]:
        """Return the cells of a Stage 00a row as the columns of 00b."""
        row: dict[str, str] = {}
        for name, cell in cells.items():
            if name not in self.drop:
                self.spread(name, cell, row)
        return row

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
            skipped = self.skip.get(name, ())
            spread_list(name, cell, self.lists[name], skipped, found)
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
