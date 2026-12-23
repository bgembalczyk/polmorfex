"""Tabular export shared by the ``raw_sources`` stage."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.raw_sources.constants import (
    MORFEUSZ_REQUIRED_COLUMNS,
)
from polmorfex.pipeline.raw_sources.hooks import TABULAR_RULES, TabularRules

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
    rules = TABULAR_RULES.get(tables.source, TabularRules())
    annotation = ("annotation_json",) if rules.annotated else ()
    table = tables.jsonl("records", columns, annotation)
    in_copyright = False
    for number, line in enumerate(iterator, start=1):
        text = line.rstrip("\r\n")
        if text.startswith("#<COPYRIGHT>"):
            in_copyright = True
        if rules.morfeusz and (
            in_copyright or text.startswith("#") or not text.strip()
        ):
            # The dictionary id and copyright notice are not data.
            if text.startswith("#</COPYRIGHT>"):
                in_copyright = False
            continue
        cells = text.split("\t")
        if rules.morfeusz and len(cells) >= MORFEUSZ_REQUIRED_COLUMNS:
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
