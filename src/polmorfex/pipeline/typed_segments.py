"""Columnar storage for typed segments passed from Stage 03d to 04."""

import heapq
import json
from itertools import pairwise
from typing import TYPE_CHECKING, NamedTuple, cast

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.pipeline.morph_stats import MorphPiece

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

BATCH_SIZE = 65_536
STREAM_RANGES_KEY = b"polmorfex_stream_ranges"

PIECE_TYPE = pa.struct(
    [
        pa.field("morph", pa.string(), nullable=False),
        pa.field("role", pa.string(), nullable=False),
        pa.field("origin", pa.string(), nullable=False),
        pa.field("canonical", pa.string(), nullable=False),
    ]
)

TYPED_SEGMENTS_SCHEMA = pa.schema(
    [
        pa.field("word", pa.string(), nullable=False),
        pa.field("base_lemma", pa.string(), nullable=False),
        pa.field("analysis_source", pa.string(), nullable=False),
        pa.field("is_citation", pa.bool_(), nullable=False),
        pa.field("proper", pa.bool_(), nullable=False),
        pa.field("pos", pa.string(), nullable=False),
        pa.field("source_mask", pa.int64(), nullable=False),
        pa.field("nkjp1m_freq", pa.int64(), nullable=False),
        pa.field("tags", pa.string(), nullable=False),
        pa.field("zero_ending", pa.bool_(), nullable=False),
        pa.field("has_infl_prefix", pa.bool_(), nullable=False),
        pa.field("segments", pa.list_(PIECE_TYPE), nullable=False),
    ]
)


class TypedSegmentRow(NamedTuple):
    """One segmented analysis passed from Stage 03d to Stage 04."""

    word: str
    base_lemma: str
    analysis_source: str
    is_citation: bool
    proper: bool
    pos: str
    source_mask: int
    nkjp1m_freq: int
    tags: str
    zero_ending: bool
    has_infl_prefix: bool
    segments: tuple[MorphPiece, ...]


class TypedSegmentsWriter:
    """Stream typed segment rows into a compressed Parquet artifact."""

    def __init__(self, path: Path) -> None:
        """Open a Parquet writer for ``path``."""
        self.path = path
        self.rows = 0
        self._buffer: list[TypedSegmentRow] = []
        self._row_groups = 0
        self._stream_starts: list[int] = [0]
        self._writer = pq.ParquetWriter(
            path, TYPED_SEGMENTS_SCHEMA, compression="zstd"
        )

    def mark_stream_boundary(self) -> None:
        """Flush buffered rows and start a new sorted row-group run."""
        self._flush()
        if self._stream_starts[-1] != self._row_groups:
            self._stream_starts.append(self._row_groups)

    def write(self, row: TypedSegmentRow) -> None:
        """Buffer ``row`` and flush when a row group is full."""
        self._buffer.append(row)
        self.rows += 1
        if len(self._buffer) >= BATCH_SIZE:
            self._flush()

    def _flush(self) -> None:
        if not self._buffer:
            return
        rows = self._buffer
        segments_col = [
            [
                {
                    "morph": piece.morph,
                    "role": piece.role,
                    "origin": piece.origin,
                    "canonical": piece.canonical,
                }
                for piece in row.segments
            ]
            for row in rows
        ]
        table = pa.table(
            {
                "word": [row.word for row in rows],
                "base_lemma": [row.base_lemma for row in rows],
                "analysis_source": [row.analysis_source for row in rows],
                "is_citation": [row.is_citation for row in rows],
                "proper": [row.proper for row in rows],
                "pos": [row.pos for row in rows],
                "source_mask": [row.source_mask for row in rows],
                "nkjp1m_freq": [row.nkjp1m_freq for row in rows],
                "tags": [row.tags for row in rows],
                "zero_ending": [row.zero_ending for row in rows],
                "has_infl_prefix": [row.has_infl_prefix for row in rows],
                "segments": segments_col,
            },
            schema=TYPED_SEGMENTS_SCHEMA,
        )
        self._writer.write_table(table)
        self._row_groups += 1
        self._buffer.clear()

    def close(self) -> None:
        """Flush buffered rows, attach stream metadata, and close."""
        self._flush()
        ranges: list[list[int]] = []
        starts = [*self._stream_starts, self._row_groups]
        for start, stop in pairwise(starts):
            if start < stop:
                ranges.append([start, stop])
        self._writer.add_key_value_metadata(
            {STREAM_RANGES_KEY: json.dumps(ranges).encode("utf-8")}
        )
        self._writer.close()


def _iter_row_groups(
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
        meta = table.schema_arrow.metadata or {}
        raw = meta.get(STREAM_RANGES_KEY)
        ranges: list[list[int]] = (
            json.loads(raw.decode("utf-8")) if raw else [[0, total]]
        )
    if len(ranges) <= 1:
        yield from _iter_row_groups(path, list(range(total)))
        return
    streams = [
        _iter_row_groups(path, list(range(start, stop)))
        for start, stop in ranges
    ]
    yield from heapq.merge(
        *streams,
        key=lambda row: (row.word, row.base_lemma, row.analysis_source),
    )
