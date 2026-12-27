"""Read the rows of one table with their shared cells in place."""

from itertools import repeat
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    read_tsv_batches_arrow,
    read_tsv_header,
    str_column,
)
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.shared_cells.constants import SHARED_CELLS_KEY
from polmorfex.pipeline.shared_cells.functions import unfold_names

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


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
