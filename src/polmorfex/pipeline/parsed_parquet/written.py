"""Writing normalized records to Parquet files."""

from contextlib import ExitStack
from itertools import batched
from typing import TYPE_CHECKING, Any, NamedTuple

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from polmorfex.pipeline.parsed_parquet.constants import (
    REQUIRED,
    ROW_GROUP_SIZE,
    SCHEMA,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from pathlib import Path

    from polmorfex.pipeline.normalized_words import Normalized
    from polmorfex.pipeline.types import ParquetBatch

# ``pyarrow.compute`` has overloads that the stubs do not follow.
COMPUTE: Any = pc


class Written(NamedTuple):
    """The rows of a written table, and the columns it kept."""

    rows: int
    columns: tuple[str, ...]

    @classmethod
    def write_parquet(
        cls,
        path: Path,
        source: str,
        items: Iterable[Normalized],
    ) -> Written:
        """Write normalized records in ordered, bounded row groups.

        The table has the required columns and those that have a value
        in some row. It is first written whole, to find out which those
        are.
        """
        count = 0
        used = set(REQUIRED)
        full = path.with_name(f"{path.name}.full")
        records = (item.parquet_row(source) for item in items)
        batches = batched(records, ROW_GROUP_SIZE, strict=False)
        try:
            with ExitStack() as stack:
                writer = stack.enter_context(
                    pq.ParquetWriter(full, SCHEMA, compression="zstd")
                )
                for table in map(cls.arrow_table, batches):
                    writer.write_table(table)
                    count += table.num_rows
                    used.update(
                        name
                        for name in table.schema.names
                        if name not in used and cls._has_values(table[name])
                    )
            columns = tuple(name for name in SCHEMA.names if name in used)
            cls._keep_columns(full, path, columns)
        finally:
            full.unlink(missing_ok=True)
        return cls(count, columns)

    @staticmethod
    def _has_values(column: pa.ChunkedArray[pa.Scalar[pa.DataType]]) -> bool:
        """Tell whether any row of ``column`` is not empty.

        Null, an empty text and an empty list of links are empty.
        """
        kind = column.type
        if pa.types.is_struct(kind):
            return column.null_count < len(column)
        if pa.types.is_list(kind):
            sizes = COMPUTE.list_value_length(column)
            return bool(COMPUTE.any(COMPUTE.greater(sizes, 0)).as_py())
        return bool(COMPUTE.any(COMPUTE.not_equal(column, "")).as_py())

    @staticmethod
    def _keep_columns(
        source: Path, target: Path, columns: Sequence[str]
    ) -> None:
        """Copy ``columns`` of ``source``, one row group at a time."""
        schema = pa.schema([SCHEMA.field(name) for name in columns])
        with (
            pq.ParquetFile(source) as table,
            pq.ParquetWriter(target, schema, compression="zstd") as writer,
        ):
            for group in range(table.num_row_groups):
                rows = table.read_row_group(group, columns=list(columns))
                writer.write_table(rows.cast(schema))

    @staticmethod
    def arrow_table(batch: ParquetBatch) -> pa.Table:
        """Encode one row group using the explicit schema."""
        arrays = [
            pa.array(column, type=field.type)
            for field, column in zip(
                SCHEMA, zip(*batch, strict=True), strict=True
            )
        ]
        return pa.Table.from_arrays(arrays, schema=SCHEMA)
