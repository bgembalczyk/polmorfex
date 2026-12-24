"""Reading helpers for the typed segments Parquet storage."""

import heapq
import json
from itertools import pairwise
from typing import TYPE_CHECKING, cast

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.core.io import bool_column, int_column, str_column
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
            words = str_column(batch, "word")
            lemmas = str_column(batch, "base_lemma")
            sources = str_column(batch, "analysis_source")
            citations = bool_column(batch, "is_citation")
            propers = bool_column(batch, "proper")
            poses = str_column(batch, "pos")
            masks = int_column(batch, "source_mask")
            freqs = int_column(batch, "nkjp1m_freq")
            tags = str_column(batch, "tags")
            zeros = bool_column(batch, "zero_ending")
            prefixes = bool_column(batch, "has_infl_prefix")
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
