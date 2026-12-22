"""Reading helpers for the typed segments Parquet storage."""

import heapq
import json
from itertools import pairwise
from typing import TYPE_CHECKING, cast

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.pipeline.morph_stats import MorphPiece
from polmorfex.pipeline.typed_segments.constants import (
    BATCH_SIZE,
    STREAM_RANGES_KEY,
)
from polmorfex.pipeline.typed_segments.named_tuples import TypedSegmentRow

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def iter_row_groups(
    path: Path, row_groups: list[int]
) -> Iterator[TypedSegmentRow]:
    """Stream typed segment rows from selected ``row_groups``."""
    with pq.ParquetFile(path) as table:
        for batch in table.iter_batches(
            BATCH_SIZE, row_groups=row_groups, use_threads=False
        ):
            words = cast("list[str]", batch.column("word").to_pylist())
            lemmas = cast("list[str]", batch.column("base_lemma").to_pylist())
            sources = cast(
                "list[str]", batch.column("analysis_source").to_pylist()
            )
            citations = cast(
                "list[bool]", batch.column("is_citation").to_pylist()
            )
            propers = cast("list[bool]", batch.column("proper").to_pylist())
            poses = cast("list[str]", batch.column("pos").to_pylist())
            masks = cast("list[int]", batch.column("source_mask").to_pylist())
            freqs = cast("list[int]", batch.column("nkjp1m_freq").to_pylist())
            tags = cast("list[str]", batch.column("tags").to_pylist())
            zeros = cast("list[bool]", batch.column("zero_ending").to_pylist())
            prefixes = cast(
                "list[bool]", batch.column("has_infl_prefix").to_pylist()
            )
            seg_array = cast(
                "pa.ListArray[pa.Scalar[pa.DataType]]",
                batch.column("segments"),
            )
            struct_vals = cast("pa.StructArray", seg_array.values)
            flat_pieces = [
                MorphPiece(morph, role, origin, canonical)
                for morph, role, origin, canonical in zip(
                    cast("list[str]", struct_vals.field("morph").to_pylist()),
                    cast("list[str]", struct_vals.field("role").to_pylist()),
                    cast("list[str]", struct_vals.field("origin").to_pylist()),
                    cast(
                        "list[str]",
                        struct_vals.field("canonical").to_pylist(),
                    ),
                    strict=True,
                )
            ]
            offsets = cast("list[int]", seg_array.offsets.to_pylist())
            for idx, (start, stop) in enumerate(pairwise(offsets)):
                yield TypedSegmentRow(
                    word=words[idx],
                    base_lemma=lemmas[idx],
                    analysis_source=sources[idx],
                    is_citation=citations[idx],
                    proper=propers[idx],
                    pos=poses[idx],
                    source_mask=masks[idx],
                    nkjp1m_freq=freqs[idx],
                    tags=tags[idx],
                    zero_ending=zeros[idx],
                    has_infl_prefix=prefixes[idx],
                    segments=tuple(flat_pieces[start:stop]),
                )


def iter_typed_segments(path: Path) -> Iterator[TypedSegmentRow]:
    """Stream typed segment rows in canonical sorted order."""
    with pq.ParquetFile(path) as table:
        total = table.num_row_groups
        if total == 0:
            return
        meta = table.metadata.metadata or {}
        raw = meta.get(STREAM_RANGES_KEY)
        ranges: list[list[int]] = (
            json.loads(raw.decode("utf-8")) if raw else [[0, total]]
        )
    if len(ranges) <= 1:
        yield from iter_row_groups(path, list(range(total)))
        return
    streams = [
        iter_row_groups(path, list(range(start, stop)))
        for start, stop in ranges
    ]
    yield from heapq.merge(
        *streams,
        key=lambda row: (row.word, row.base_lemma, row.analysis_source),
    )
