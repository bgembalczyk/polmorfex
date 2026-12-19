"""Columnar storage for normalized source records."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from functools import partial
from itertools import batched, pairwise, repeat
from math import ceil
from typing import TYPE_CHECKING, cast

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.core.morphology import canonical_word
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.normalized_words import Normalized
    from polmorfex.readers import EntryReader

PARQUET_FILENAME = "entries.parquet"
KEY_COLUMNS = ("form_key", "lemma_key")
PROVENANCE = ("source_file", "source_table", "source_row", "source_field")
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
    "source_row": pa.int64(),
}
SCHEMA = pa.schema(
    [
        pa.field(
            name,
            FIELD_TYPES.get(name, pa.string()),
            nullable=name == "inflection",
        )
        for name in (*Entry._fields, *KEY_COLUMNS, "sources", *PROVENANCE)
    ]
)
EMPTY_ENTRY = Entry("")

type ArrowList = pa.ListArray[pa.Scalar[pa.DataType]]


def parquet_row(item: Normalized, source: str) -> tuple[object, ...]:
    """Keep native Unicode and nested relation and inflection values."""
    entry, origin = item
    return (
        *entry,
        canonical_word(entry.form),
        canonical_word(entry.lemma),
        source,
        origin["source_file"],
        origin["source_table"],
        int(origin["source_row"]),
        origin["source_field"],
    )


def write_parquet(
    path: Path,
    source: str,
    items: Iterable[Normalized],
    *,
    threaded: bool = False,
) -> int:
    """Write normalized records in ordered, bounded row groups."""
    count = 0
    records = map(partial(parquet_row, source=source), items)
    batches = batched(records, ROW_GROUP_SIZE, strict=False)
    with ExitStack() as stack:
        writer = stack.enter_context(
            pq.ParquetWriter(path, SCHEMA, compression="zstd")
        )
        tables = (
            encode_batches(
                batches, stack.enter_context(ThreadPoolExecutor(max_workers=1))
            )
            if threaded
            else map(arrow_table, batches)
        )
        for table in tables:
            writer.write_table(table)
            count += table.num_rows
    return count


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


def batch_entries(batch: pa.RecordBatch) -> Iterator[Entry]:
    """Restore entries, using defaults for unrequested fields."""
    data: dict[str, Iterable[object]] = {}
    for name, array in zip(batch.schema.names, batch.columns, strict=True):
        if name == "links":
            data[name] = decode_links(cast("ArrowList", array))
        elif name == "inflection":
            data[name] = decode_inflection(cast("pa.StructArray", array))
        else:
            data[name] = array.to_pylist()
    columns = (
        data.get(name, repeat(default, batch.num_rows))
        for name, default in zip(Entry._fields, EMPTY_ENTRY, strict=True)
    )
    yield from map(Entry._make, zip(*columns, strict=True))


def read_parquet(
    path: Path, groups: range, columns: tuple[str, ...]
) -> Iterator[Entry]:
    """Read only the fields needed by the consumer."""
    with pq.ParquetFile(path) as table:
        for batch in table.iter_batches(
            READ_BATCH_SIZE,
            row_groups=list(groups),
            columns=list(columns),
            use_threads=False,
        ):
            yield from batch_entries(batch)


def parquet_readers(
    path: Path, workers: int, columns: Sequence[str]
) -> list[EntryReader]:
    """Split Parquet row groups into ordered ranges for workers."""
    with pq.ParquetFile(path) as table:
        if not table.schema_arrow.equals(SCHEMA):
            msg = f"Unexpected Parquet schema in {path}"
            raise ValueError(msg)
        groups = table.num_row_groups
    step = max(1, ceil(groups / max(1, workers // 2)))
    return [
        partial(
            read_parquet,
            path,
            range(start, min(start + step, groups)),
            tuple(columns),
        )
        for start in range(0, max(1, groups), step)
    ]
