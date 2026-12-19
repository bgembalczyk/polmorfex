"""Parquet exporter of the ``raw_sources`` stage."""

import base64
from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources.json_export import json_table

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables


def export_parquet(tables: Tables, path: Path) -> None:
    """Export native Parquet records and schema as JSONL."""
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
    meta = tables.jsonl("schema", ("field", "type", "nullable"))
    for field in parquet.schema_arrow:
        tables.row(meta, (field.name, str(field.type), field.nullable))
    metadata = tables.jsonl("metadata", ("key", "value_base64"))
    for key, value in (parquet.metadata.metadata or {}).items():
        tables.row(
            metadata,
            (key.decode("utf-8"), base64.b64encode(value).decode("ascii")),
        )
