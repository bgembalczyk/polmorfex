"""Merger restoring relational etymology links for Stage 00b."""

import json
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import (
    json_text,
    read_tsv_batches_arrow,
    str_column,
)
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.etymology_cleanup.constants import (
    ETYMOLOGY_LINK_COLUMNS,
    ETYMOLOGY_LINK_JSON_COLUMNS,
    ETYMOLOGY_LINKS_KEY,
)
from polmorfex.pipeline.etymology_cleanup.etymology_link_row import (
    default_link_page,
    link_anchor,
)
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path


class EtymologyLinkMerger:
    """Restore ``etymology_links`` from ``etymology_links.tsv``."""

    def __init__(self, path: Path, summary: Mapping[str, Any]) -> None:
        """Load relational etymology links keyed by ``record_row``."""
        self._rows: dict[int, list[list[str]]] = {}
        if not (meta := summary.get(ETYMOLOGY_LINKS_KEY)):
            return
        links_path = resolve_dictionary_path(
            path, str(summary["path"]), str(meta["path"])
        )
        columns = list(ETYMOLOGY_LINK_COLUMNS)
        dropped = meta.get(DROPPED_COLUMNS_KEY)
        for batch in read_tsv_batches_arrow(links_path, columns, dropped):
            row_nums = cast(
                "list[str]", batch.column("record_row").to_pylist()
            )
            cells = [
                str_column(batch, name) for name in ETYMOLOGY_LINK_JSON_COLUMNS
            ]
            for r_s, *values in zip(row_nums, *cells, strict=True):
                display, page, lang, sense = (
                    str(json.loads(v)) if v else "" for v in values
                )
                page = page or default_link_page(display, lang)
                anchor = link_anchor(page, lang, sense)
                target = f"{page}#{anchor}" if anchor else page
                self._rows.setdefault(int(r_s), []).append([display, target])

    @property
    def active(self) -> bool:
        """Return whether relational etymology links are attached."""
        return bool(self._rows)

    def merge_into(self, position: int, cells: dict[str, str]) -> None:
        """Restore ``etymology_links`` JSON cell at 1-based row."""
        links = self._rows.get(position)
        cells["etymology_links"] = json_text(links) if links else ""
