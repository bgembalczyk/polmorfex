"""Writing normalized records to Parquet files."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from functools import partial
from itertools import batched
from typing import TYPE_CHECKING, Any, NamedTuple

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from polmorfex.core.morphology import canonical_word
from polmorfex.pipeline.nested_columns import to_arrow
from polmorfex.pipeline.parsed_parquet.constants import (
    NESTED,
    REQUIRED,
    ROW_GROUP_SIZE,
    SCHEMA,
)
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.types import Normalized

# ``pyarrow.compute`` has overloads that the stubs do not follow.
COMPUTE: Any = pc


def parquet_row(item: Normalized, source: str) -> tuple[object, ...]:
    """Keep native Unicode and nested relation and inflection values."""
    entry, origin = item
    return (
        *(
            to_arrow(value) if name in NESTED else value
            for name, value in zip(Entry._fields, entry, strict=True)
        ),
        canonical_word(entry.form),
        canonical_word(entry.lemma),
        source,
        origin["source_table"],
        origin["source_field"],
    )


class Written(NamedTuple):
    """The rows of a written table, and the columns it kept."""

    rows: int
    columns: tuple[str, ...]


def has_values(column: pa.ChunkedArray[pa.Scalar[pa.DataType]]) -> bool:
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


def write_parquet(
    path: Path,
    source: str,
    items: Iterable[Normalized],
    *,
    threaded: bool = False,
) -> Written:
    """Write normalized records in ordered, bounded row groups.

    The table has the required columns and those that have a value in
    some row. It is first written whole, to find out which those are.
    """
    count = 0
    used = set(REQUIRED)
    full = path.with_name(f"{path.name}.full")
    records = map(partial(parquet_row, source=source), items)
    batches = batched(records, ROW_GROUP_SIZE, strict=False)
    try:
        with ExitStack() as stack:
            writer = stack.enter_context(
                pq.ParquetWriter(full, SCHEMA, compression="zstd")
            )
            tables = (
                encode_batches(
                    batches,
                    stack.enter_context(ThreadPoolExecutor(max_workers=1)),
                )
                if threaded
                else map(arrow_table, batches)
            )
            for table in tables:
                writer.write_table(table)
                count += table.num_rows
                used.update(
                    name
                    for name in table.schema.names
                    if name not in used and has_values(table[name])
                )
        columns = tuple(name for name in SCHEMA.names if name in used)
        keep_columns(full, path, columns)
    finally:
        full.unlink(missing_ok=True)
    return Written(count, columns)


def keep_columns(source: Path, target: Path, columns: Sequence[str]) -> None:
    """Copy ``columns`` of ``source``, one row group at a time."""
    schema = pa.schema([SCHEMA.field(name) for name in columns])
    with (
        pq.ParquetFile(source) as table,
        pq.ParquetWriter(target, schema, compression="zstd") as writer,
    ):
        for group in range(table.num_row_groups):
            rows = table.read_row_group(group, columns=list(columns))
            writer.write_table(rows.cast(schema))


def encode_batches(
    batches: Iterable[Sequence[tuple[object, ...]]], pool: ThreadPoolExecutor
) -> Iterator[pa.Table]:
    """Overlap bounded Arrow encoding and ordered Parquet writes."""
    yield from pool.map(arrow_table, batches, buffersize=2)


def arrow_table(rows: Sequence[tuple[object, ...]]) -> pa.Table:
    """Encode one row group using the explicit schema."""
    arrays = [
        pa.array(column, type=field.type)
        for field, column in zip(SCHEMA, zip(*rows, strict=True), strict=True)
    ]
    return pa.Table.from_arrays(arrays, schema=SCHEMA)
