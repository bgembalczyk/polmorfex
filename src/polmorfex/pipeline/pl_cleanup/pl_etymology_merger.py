"""Merger class of the Kaikki PL cleanup package."""

from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.pl_cleanup.constants import (
    PL_DERIVED_TEXT_KEY,
    PL_ETYMOLOGY_KEY,
    PL_NO_TEXT_KEY,
)
from polmorfex.pipeline.pl_cleanup.functions import (
    derive_etymology_text,
    iter_pl_etymology_links,
    iter_pl_etymology_texts,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


class PlEtymologyMerger:
    """Stream Kaikki PL etymology TSVs back into row cells."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open streaming iterators for Kaikki PL etymology tables."""
        meta: Mapping[str, Any] | None = summary.get(PL_ETYMOLOGY_KEY)
        self.active = meta is not None
        self._text_stream: Iterator[tuple[int, str]] = iter(())
        self._text_head: tuple[int, str] | None = None
        self._link_stream: Iterator[tuple[int, list[list[str]]]] = iter(())
        self._link_head: tuple[int, list[list[str]]] | None = None
        self._derived_text: Mapping[str, Any] | None = None
        self._no_text: frozenset[int] = frozenset()
        if meta is None:
            return
        self._derived_text = meta.get(PL_DERIVED_TEXT_KEY)
        if self._derived_text:
            self._no_text = frozenset(
                self._derived_text.get(PL_NO_TEXT_KEY, ())
            )
        table_rel = str(summary["path"])
        text_meta: Mapping[str, Any] | None = meta.get("texts_file")
        if text_meta and text_meta.get("path"):
            text_path = resolve_dictionary_path(
                table_path, table_rel, str(text_meta["path"])
            )
            self._text_stream = iter_pl_etymology_texts(text_path)
            self._text_head = next(self._text_stream, None)
        link_meta: Mapping[str, Any] | None = meta.get("links_file")
        if link_meta and link_meta.get("path"):
            link_path = resolve_dictionary_path(
                table_path, table_rel, str(link_meta["path"])
            )
            self._link_stream = iter_pl_etymology_links(
                link_path, link_meta.get(DROPPED_COLUMNS_KEY)
            )
            self._link_head = next(self._link_stream, None)

    def merge_texts_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore ``etymology_texts`` cell at 1-based ``row_num``."""
        if not self.active:
            return
        if self._text_head is not None and self._text_head[0] == row_num:
            _, text_val = self._text_head
            cells["etymology_texts"] = text_val
            self._text_head = next(self._text_stream, None)
        elif (
            self._derived_text
            and row_num not in self._no_text
            and self._link_head is not None
            and self._link_head[0] == row_num
        ):
            displays = [display for display, _ in self._link_head[1]]
            cells["etymology_texts"] = json_text(
                derive_etymology_text(displays, self._derived_text)
            )
        else:
            cells["etymology_texts"] = ""

    def merge_links_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore ``etymology_links`` cell at 1-based ``row_num``."""
        if not self.active:
            return
        if self._link_head is not None and self._link_head[0] == row_num:
            _, links = self._link_head
            cells["etymology_links"] = json_text(links)
            self._link_head = next(self._link_stream, None)
        else:
            cells["etymology_links"] = ""
