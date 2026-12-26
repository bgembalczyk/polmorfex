"""Store cells that many rows of a table share once, in another table.

The cells of the shared columns are taken together: each combination
is a row of the shared table, and the rows of the main table have the
number of that row instead, counted from 1. The columns are those of
the written table, after a column was split or its values replaced.
"""

from dataclasses import dataclass
from itertools import chain, repeat
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    read_tsv_batches_arrow,
    read_tsv_header,
    str_column,
)
from polmorfex.core.source_registry import SourceRegistry
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path

SHARED_CELLS_KEY = "shared_cells"


@dataclass(frozen=True, slots=True)
class SharedCells:
    """The ``columns`` kept in ``table_name``.

    ``key_column`` is the column of the main table with the row number
    in the shared table, which does not store it. ``word_column`` is
    the column whose word puts a row of the shared table in the public
    sample.
    """

    table_name: str
    key_column: str
    columns: tuple[str, ...]
    word_column: str


SHARED_CELLS: SourceRegistry[SharedCells] = SourceRegistry("SHARED_CELLS")


def shared_cells_for(
    source: str, columns: Sequence[str]
) -> SharedCells | None:
    """Return the rule of ``source`` if its columns are present."""
    spec = SHARED_CELLS.get(source)
    if spec is None or not set(spec.columns) <= set(columns):
        return None
    return spec


def fold_names(columns: Sequence[str], spec: SharedCells) -> list[str]:
    """Put the key in the place of the first shared column."""
    return [
        spec.key_column if name == spec.columns[0] else name
        for name in columns
        if name not in spec.columns[1:]
    ]


def unfold_names(
    columns: Sequence[str], summary: Mapping[str, Any]
) -> list[str]:
    """Put the shared columns in the place of their key."""
    meta = summary.get(SHARED_CELLS_KEY)
    if meta is None:
        return list(columns)
    return list(
        chain.from_iterable(
            meta["value_columns"] if name == meta["key_column"] else (name,)
            for name in columns
        )
    )


class SharedCellsReader:
    """Read the rows of one table with their shared cells in place."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load the shared table, if the table has one."""
        self._path = table_path
        self._stored = read_tsv_header(table_path)
        dropped = summary.get(DROPPED_COLUMNS_KEY, {})
        self._dropped = tuple(dropped.values())
        self.header = [*unfold_names(self._stored, summary), *dropped]
        self._key = ""
        self._lookup: list[dict[str, str]] = []
        meta = summary.get(SHARED_CELLS_KEY)
        if meta is None:
            return
        self._key = str(meta["key_column"])
        names = [str(name) for name in meta["value_columns"]]
        path = resolve_dictionary_path(
            table_path, str(summary["path"]), str(meta["path"])
        )
        self._lookup = [{} for _ in names]
        constants = meta.get(DROPPED_COLUMNS_KEY, {})
        stored = [name for name in names if name not in constants]
        rows = 0
        for batch in read_tsv_batches_arrow(path, stored):
            numbers = range(rows + 1, rows + batch.num_rows + 1)
            keys = [str(number) for number in numbers]
            rows += batch.num_rows
            for name, lookup in zip(names, self._lookup, strict=True):
                cells = (
                    repeat(constants[name], batch.num_rows)
                    if name in constants
                    else str_column(batch, name)
                )
                lookup.update(zip(keys, cells, strict=True))

    def rows(self) -> Iterator[tuple[str, ...]]:
        """Yield the cells of each row, in the order of ``header``."""
        for batch in read_tsv_batches_arrow(self._path, self._stored):
            columns: list[list[str]] = []
            for name in self._stored:
                cells = str_column(batch, name)
                if name == self._key:
                    columns.extend(
                        [lookup[key] for key in cells]
                        for lookup in self._lookup
                    )
                else:
                    columns.append(cells)
            for stored in zip(*columns, strict=True):
                yield (*stored, *self._dropped)
