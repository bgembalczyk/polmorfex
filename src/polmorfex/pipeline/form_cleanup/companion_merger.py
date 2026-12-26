"""Merges companion TSV tables onto rows in stage 00b cleanup."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.pipeline.form_cleanup.constants import (
    COMPANION_TABLES_KEY,
    ROW_KEY_COLUMNS,
)
from polmorfex.pipeline.form_cleanup.functions import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


def _iter_long_companion_file(
    path: Path, key_col: str, long_col: str, val_col: str
) -> Iterator[tuple[int, dict[str, str]]]:
    """Stream grouped ``(row_num, {val_col: json_list})`` entries."""
    current_row: int | None = None
    items: list[object] = []
    for batch in read_tsv_batches_arrow(path, [key_col, long_col]):
        keys = str_column(batch, key_col)
        vals = str_column(batch, long_col)
        for key_s, val_s in zip(keys, vals, strict=True):
            row_num = int(key_s)
            if current_row is not None and row_num != current_row:
                yield current_row, {val_col: json_text(items)}
                items = []
            current_row = row_num
            items.append(json.loads(val_s))
    if current_row is not None:
        yield current_row, {val_col: json_text(items)}


class CompanionMerger:
    """Join row-streamed companion TSVs onto rows."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open the streaming iterators of the companion tables."""
        self._streams: list[
            tuple[
                tuple[str, ...],
                str,
                Iterator[tuple[int, dict[str, str]]],
                tuple[int, dict[str, str]] | None,
            ]
        ] = []
        raw_tables: Mapping[str, Mapping[str, Any]] = summary.get(
            COMPANION_TABLES_KEY, {}
        )
        if not raw_tables:
            return
        table_rel = str(summary["path"])
        for meta in raw_tables.values():
            key_col = str(meta["key_column"])
            val_cols = tuple(str(c) for c in meta["value_columns"])
            default_val = str(meta.get("default_value", ""))
            rel_path = meta.get("path")
            long_col = str(meta.get("long_format_column", ""))
            if key_col not in ROW_KEY_COLUMNS or (
                rel_path and not (long_col and len(val_cols) == 1)
            ):
                msg = f"Unsupported companion table of {key_col!r}"
                raise ValueError(msg)
            if rel_path:
                comp_path = resolve_dictionary_path(
                    table_path, table_rel, str(rel_path)
                )
                stream = _iter_long_companion_file(
                    comp_path, key_col, long_col, val_cols[0]
                )
                head = next(stream, None)
            else:
                stream = iter(())
                head = None
            self._streams.append((val_cols, default_val, stream, head))

    @property
    def active(self) -> bool:
        """Return whether at least one companion table is attached."""
        return bool(self._streams)

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Inject companion column values for 1-based ``row_num``."""
        for idx, (val_cols, default_val, stream, head) in enumerate(
            self._streams
        ):
            if head is not None and head[0] == row_num:
                cells.update(head[1])
                for col in val_cols:
                    cells.setdefault(col, default_val)
                self._streams[idx] = (
                    val_cols,
                    default_val,
                    stream,
                    next(stream, None),
                )
            else:
                for col in val_cols:
                    cells.setdefault(col, default_val)
