"""Reading normalized records from Parquet files."""

from functools import partial
from itertools import pairwise, repeat
from math import ceil
from typing import TYPE_CHECKING, cast

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.pipeline.nested_columns import decoder_for
from polmorfex.pipeline.parsed_parquet.constants import (
    EMPTY_ENTRY,
    HINTS,
    NESTED,
    READ_BATCH_SIZE,
    REQUIRED,
    SCHEMA,
)
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

    from polmorfex.core.types import RelationKey
    from polmorfex.pipeline.types import ArrowList, BatchReader
    from polmorfex.readers import EntryReader


def grouped_values[T](
    array: ArrowList, values: Sequence[T]
) -> Iterator[tuple[T, ...]]:
    """Rebuild lists from Arrow offsets and flat values."""
    for start, stop in pairwise(array.offsets.to_pylist()):
        yield tuple(values[start:stop])


def decode_links(
    array: ArrowList,
) -> Iterator[tuple[RelationKey, ...]]:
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
    return grouped_values(array, cast("list[RelationKey]", links))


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
