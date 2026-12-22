"""Streaming Parquet writer for typed segment rows."""

import json
from itertools import pairwise
from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.pipeline.typed_segments.constants import (
    BATCH_SIZE,
    STREAM_RANGES_KEY,
    TYPED_SEGMENTS_SCHEMA,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.typed_segments.named_tuples import (
        TypedSegmentRow,
    )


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
