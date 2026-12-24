"""JSON exporters of the ``raw_sources`` stage."""

import gzip
import html
import json
import re
from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources.hooks import PARAGRAPH_ONLY
from polmorfex.readers import json_values

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path
    from typing import Any

    from polmorfex.core.io.sampled_jsonl_writer import SampledJsonlWriter
    from polmorfex.pipeline.raw_sources.tables import Tables


def json_records(path: Path) -> Iterator[dict[str, Any]]:
    """Yield the records of a JSON or JSON Lines file."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)
    else:
        yield from json_values(path)


def json_table(
    tables: Tables, records: Iterable[dict[str, Any]], columns: Sequence[str]
) -> None:
    """Write JSON objects, preserving absent and null fields."""
    names = ("split", *columns) if tables.split else tuple(columns)
    table = tables.jsonl("records", names, columns)
    for record in records:
        tables.record(
            table,
            {"split": tables.split, **record} if tables.split else record,
        )


def export_json(tables: Tables, path: Path) -> None:
    """Export a JSON file, with extra tables for some sources."""
    # The page record only wraps the paragraphs with its id, date and
    # title, so Psychatog exports the paragraphs alone.
    paragraph_only = tables.source in PARAGRAPH_ONLY
    table = None if paragraph_only else tables.jsonl("records", ())
    columns: set[str] = set()
    paragraphs = (
        tables.jsonl(
            "paragraphs",
            ("page_id", "paragraph", "html", "text", "strong"),
            ("strong",),
        )
        if paragraph_only
        else None
    )
    for raw_record in json_records(path):
        record = (
            {"split": tables.split, **raw_record}
            if tables.split
            else raw_record
        )
        columns.update(record)
        if table is not None:
            tables.record(table, record)
        if paragraphs is not None:
            write_json_paragraphs(tables, paragraphs, record)
    if table is not None:
        names = sorted(columns)
        table.set_columns((*names, "dataset"), names)


def write_json_paragraphs(
    tables: Tables, paragraphs: SampledJsonlWriter, record: dict[str, Any]
) -> None:
    """Write WordPress paragraphs from an already decoded record."""
    body = record["content"]["rendered"]
    for number, block in enumerate(
        re.findall(r"<p\b[^>]*>.*?</p>", body, re.DOTALL | re.IGNORECASE),
        start=1,
    ):
        text = html.unescape(re.sub(r"<[^>]+>", "", block))
        bold = re.findall(
            r"<strong\b[^>]*>(?P<text>.*?)</strong>",
            block,
            re.DOTALL | re.IGNORECASE,
        )
        tables.row(
            paragraphs, (record.get("id", ""), number, block, text, bold)
        )
