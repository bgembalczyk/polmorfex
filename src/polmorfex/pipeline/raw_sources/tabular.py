"""Tabular export shared by the ``raw_sources`` stage."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.raw_sources.constants import (
    MORFEUSZ_REQUIRED_COLUMNS,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from polmorfex.pipeline.raw_sources.tables import Tables


def tabular(
    tables: Tables,
    lines: Iterable[str],
    columns: tuple[str, ...] | None = None,
) -> None:
    """Export tab-separated ``lines`` as the ``records`` table."""
    iterator = iter(lines)
    if columns is None:
        columns = tuple(split_tsv_line(next(iterator)))
    annotation = (
        ("annotation_json",)
        if tables.source == "unisegments_metamorphosis"
        else ()
    )
    table = tables.jsonl("records", columns, annotation)
    in_copyright = False
    for number, line in enumerate(iterator, start=1):
        text = line.rstrip("\r\n")
        if text.startswith("#<COPYRIGHT>"):
            in_copyright = True
        if tables.source in {"sgjp", "polimorf"} and (
            in_copyright or text.startswith("#") or not text.strip()
        ):
            comments = tables.jsonl("comments", ("line", "text"))
            tables.row(comments, (number, text))
            if text.startswith("#</COPYRIGHT>"):
                in_copyright = False
            continue
        cells = text.split("\t")
        if (
            tables.source in {"sgjp", "polimorf"}
            and len(cells) >= MORFEUSZ_REQUIRED_COLUMNS
        ):
            cells.extend([""] * (len(columns) - len(cells)))
        if len(cells) != len(columns):
            msg = (
                f"Unexpected column count in {tables.directory}, line {number}"
            )
            raise ValueError(msg)
        if annotation:
            try:
                value = json.loads(cells[-1])
            except json.JSONDecodeError:
                value = cells[-1]
            tables.row(table, (*cells[:-1], value))
        else:
            tables.row(table, cells)
