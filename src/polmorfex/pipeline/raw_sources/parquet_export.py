"""Parquet exporter of the ``raw_sources`` stage."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources.json_export import json_table

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables


def export_parquet(tables: Tables, path: Path) -> None:
    """Export the native Parquet records as JSONL.

    The Arrow schema and the file metadata describe the file, not the
    language, so they are not exported.
    """
    import pyarrow.parquet as pq  # noqa: PLC0415

    parquet = pq.ParquetFile(path)
    columns = tuple(parquet.schema_arrow.names)
    json_table(
        tables,
        (
            record
            for batch in parquet.iter_batches()
            for record in batch.to_pylist()
        ),
        columns,
    )
