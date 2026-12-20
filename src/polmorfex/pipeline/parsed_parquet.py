"""Columnar storage for normalized source records."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from functools import partial
from itertools import batched, pairwise, repeat
from math import ceil
from typing import TYPE_CHECKING, Any, NamedTuple, cast, get_type_hints

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from polmorfex.core.morphology import canonical_word
from polmorfex.pipeline.nested_columns import (
    arrow_type,
    decoder_for,
    to_arrow,
)
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.types import Normalized
    from polmorfex.readers import EntryReader

    type BatchReader = Callable[[], Iterator[pa.RecordBatch]]

PARQUET_FILENAME = "entries.parquet"
KEY_COLUMNS = ("form_key", "lemma_key")
PROVENANCE = ("source_table", "source_field")
ROW_GROUP_SIZE = 65_536
READ_BATCH_SIZE = 16_384
LINK = pa.struct(
    [
        pa.field(name, pa.string(), nullable=False)
        for name in ("word", "other", "relation")
    ]
)
INFLECTION = pa.struct(
    [
        pa.field("lemmas", pa.list_(pa.string()), nullable=False),
        pa.field("meta", pa.int64(), nullable=False),
        pa.field("tag", pa.string(), nullable=False),
    ]
)
FIELD_TYPES = {
    "token": pa.bool_(),
    "links": pa.list_(LINK),
    "inflection": INFLECTION,
}
HINTS = get_type_hints(Entry)
# The fields that are not text; those after ``homonym`` are nested.
NESTED = tuple(
    name
    for name in Entry._fields[Entry._fields.index("homonym") + 1 :]
    if HINTS[name] is not str
)
SCHEMA = pa.schema(
    [
        pa.field(
            name,
            FIELD_TYPES[name]
            if name in FIELD_TYPES
            else arrow_type(HINTS.get(name, str)),
            nullable=name == "inflection" or name in NESTED,
        )
        for name in (*Entry._fields, *KEY_COLUMNS, "sources", *PROVENANCE)
    ]
)
# ``pyarrow.compute`` has overloads that the stubs do not follow.
COMPUTE: Any = pc
# The columns every table has; the others are there if a value is.
REQUIRED = (
    "form",
    "token",
    "form_key",
    "sources",
    *PROVENANCE,
)
EMPTY_ENTRY = Entry("")

type ArrowList = pa.ListArray[pa.Scalar[pa.DataType]]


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
    pending = None
    for rows in batches:
        next_batch = pool.submit(arrow_table, rows)
        if pending is not None:
            yield pending.result()
        pending = next_batch
    if pending is not None:
        yield pending.result()


def arrow_table(rows: Sequence[tuple[object, ...]]) -> pa.Table:
    """Encode one row group using the explicit schema."""
    arrays = [
        pa.array(column, type=field.type)
        for field, column in zip(SCHEMA, zip(*rows, strict=True), strict=True)
    ]
    return pa.Table.from_arrays(arrays, schema=SCHEMA)


def grouped_values[T](
    array: ArrowList, values: Sequence[T]
) -> Iterator[tuple[T, ...]]:
    """Rebuild lists from Arrow offsets and flat values."""
    for start, stop in pairwise(array.offsets.to_pylist()):
        yield tuple(values[start:stop])


def decode_links(
    array: ArrowList,
) -> Iterator[tuple[tuple[str, str, str], ...]]:
    """Read the three primitive link fields together."""
    values = cast("pa.StructArray", array.values)
    if not len(values):
        return repeat((), len(array))
    links = list(
        zip(
            values.field("word").to_pylist(),
            values.field("other").to_pylist(),
            values.field("relation").to_pylist(),
            strict=True,
        )
    )
    return grouped_values(array, cast("list[tuple[str, str, str]]", links))


def decode_inflection(
    array: pa.StructArray,
) -> Iterator[tuple[tuple[str, ...], int, str] | None]:
    """Read groups of lemmas, flags and tags from primitive arrays."""
    if array.null_count == len(array):
        yield from repeat(None, len(array))
        return
    lemmas = cast("ArrowList", array.field("lemmas"))
    groups = grouped_values(lemmas, lemmas.values.to_pylist())
    for valid, group, meta, tag in zip(
        array.is_valid().to_pylist(),
        groups,
        array.field("meta").to_pylist(),
        array.field("tag").to_pylist(),
        strict=True,
    ):
        yield (
            cast("tuple[tuple[str, ...], int, str]", (group, meta, tag))
            if valid
            else None
        )


def decode_nested(
    kind: object, array: pa.Array[pa.Scalar[pa.DataType]]
) -> Iterable[object]:
    """Rebuild the nested values of ``array`` of the type ``kind``."""
    decode = decoder_for(kind)
    if array.null_count == len(array):
        return repeat(decode(None), len(array))
    if pa.types.is_list(array.type) and not len(
        cast("ArrowList", array).values
    ):
        return repeat((), len(array))
    return [decode(value) for value in array.to_pylist()]


def batch_entries(batch: pa.RecordBatch) -> Iterator[Entry]:
    """Restore entries, using defaults for unrequested fields."""
    data: dict[str, Iterable[object]] = {}
    for name, array in zip(batch.schema.names, batch.columns, strict=True):
        if name == "links":
            data[name] = decode_links(cast("ArrowList", array))
        elif name == "inflection":
            data[name] = decode_inflection(cast("pa.StructArray", array))
        elif name in NESTED:
            data[name] = decode_nested(HINTS[name], array)
        else:
            data[name] = array.to_pylist()
    columns = (
        data.get(name, repeat(default, batch.num_rows))
        for name, default in zip(Entry._fields, EMPTY_ENTRY, strict=True)
    )
    yield from map(Entry._make, zip(*columns, strict=True))


def read_parquet_batches(
    path: Path, groups: range, columns: tuple[str, ...]
) -> Iterator[pa.RecordBatch]:
    """Read selected columns of ``path`` as Arrow ``RecordBatch``es."""
    with pq.ParquetFile(path) as table:
        yield from table.iter_batches(
            READ_BATCH_SIZE,
            row_groups=list(groups),
            columns=list(columns),
            use_threads=False,
        )


def read_parquet(
    path: Path, groups: range, columns: tuple[str, ...]
) -> Iterator[Entry]:
    """Read only the fields needed by the consumer."""
    for batch in read_parquet_batches(path, groups, columns):
        yield from batch_entries(batch)


def check_schema(schema: pa.Schema, path: Path) -> None:
    """Refuse a table without a required column or with a stranger."""
    known = {field.name: field for field in SCHEMA}
    if not set(REQUIRED) <= set(schema.names) or any(
        field.name not in known or not field.equals(known[field.name])
        for field in schema
    ):
        msg = f"Unexpected Parquet schema in {path}"
        raise ValueError(msg)


def _parquet_ranges(
    path: Path, workers: int, columns: Sequence[str]
) -> tuple[tuple[str, ...], list[range]]:
    """Validate ``path`` and partition its row groups across workers."""
    with pq.ParquetFile(path) as table:
        check_schema(table.schema_arrow, path)
        present = set(table.schema_arrow.names)
        groups = table.num_row_groups
    selected = tuple(name for name in columns if name in present)
    step = max(1, ceil(groups / max(1, workers // 2)))
    ranges = [
        range(start, min(start + step, groups))
        for start in range(0, max(1, groups), step)
    ]
    return selected, ranges


def parquet_readers(
    path: Path, workers: int, columns: Sequence[str]
) -> list[EntryReader]:
    """Split Parquet row groups into ordered ranges for workers."""
    selected, ranges = _parquet_ranges(path, workers, columns)
    return [partial(read_parquet, path, span, selected) for span in ranges]


def parquet_batch_readers(
    path: Path, workers: int, columns: Sequence[str]
) -> list[BatchReader]:
    """Split Parquet row groups into ordered ``RecordBatch`` readers."""
    selected, ranges = _parquet_ranges(path, workers, columns)
    return [
        partial(read_parquet_batches, path, span, selected) for span in ranges
    ]
