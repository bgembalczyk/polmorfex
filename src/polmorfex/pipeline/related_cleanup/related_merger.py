"""Merger class of the Kaikki PL related cleanup package."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.related_cleanup.constants import (
    RELATED_COLUMNS,
    RELATED_EQUAL_SENSE_MARKER,
    RELATED_KEY,
    RELATED_PHRASES_COLUMNS,
    RELATED_SOURCE_COLUMNS,
)
from polmorfex.pipeline.related_cleanup.functions import (
    iter_groups,
    load_related_tags,
)
from polmorfex.pipeline.related_cleanup.group_stream import GroupStream
from polmorfex.pipeline.sense_coverage import decode_sense

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


class RelatedMerger:
    """Stream the related tables back into ``related.*`` cells."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open the streams and load the tags schema dictionary."""
        meta: Mapping[str, Any] | None = summary.get(RELATED_KEY)
        self.active = meta is not None
        self._tags: dict[str, object] = {}
        self._marker = RELATED_EQUAL_SENSE_MARKER
        self._headword = ""
        empty: Iterator[tuple[int, list[tuple[str, ...]]]] = iter(())
        self._related = self._phrases = GroupStream(empty)
        if meta is None:
            return
        self._marker = str(
            meta.get("equal_sense_marker", RELATED_EQUAL_SENSE_MARKER)
        )
        table_rel = str(summary["path"])
        tags_meta: Mapping[str, Any] | None = meta.get("tags_schemas_file")
        if tags_meta and tags_meta.get("path"):
            tags_path = resolve_dictionary_path(
                table_path, table_rel, str(tags_meta["path"])
            )
            self._tags = load_related_tags(tags_path)

        def stream(
            entry: Mapping[str, Any] | None, columns: tuple[str, ...]
        ) -> GroupStream:
            if not entry or not entry.get("path"):
                return GroupStream(iter(()))
            path = resolve_dictionary_path(
                table_path, table_rel, str(entry["path"])
            )
            dropped = entry.get(DROPPED_COLUMNS_KEY)
            return GroupStream(iter_groups(path, columns, dropped))

        self._related = stream(meta, RELATED_COLUMNS)
        self._phrases = stream(
            meta.get("phrases_file"), RELATED_PHRASES_COLUMNS
        )

    @staticmethod
    def _row_sense_index(cells: Mapping[str, str]) -> str:
        """Return decoded ``senses.sense_index`` scalar."""
        return decode_sense(cells.get("senses.sense_index", ""))

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore ``related.*`` cells at 1-based ``row_num``."""
        if not self.active:
            return
        headword = cells.get("word", "")
        if headword != self._headword:
            self._headword = headword
        row_si = self._row_sense_index(cells)
        items: list[tuple[object, object, object]] = [
            (json.loads(word), sense or row_si, None)
            for word, sense in self._phrases.take(row_num)
        ]
        items += self._related_items(row_num, row_si)
        if not items:
            cells.update(dict.fromkeys(RELATED_SOURCE_COLUMNS, ""))
            return
        for column, values in zip(
            RELATED_SOURCE_COLUMNS, zip(*items, strict=True), strict=True
        ):
            cells[column] = json_text(list(values))

    def _related_items(
        self, row_num: int, row_si: str
    ) -> list[tuple[object, object, object]]:
        """Return ``(word, sense_index, tags)`` of ``related.tsv``."""
        items: list[tuple[object, object, object]] = []
        for relation, w_s, t_s, s_s in self._related.take(row_num):
            word = json.loads(w_s)
            sense: object = None
            if s_s:
                sense = row_si if s_s == self._marker else s_s
            items.append(
                (
                    f"{relation} {word}" if relation else word,
                    sense,
                    self._tags[t_s] if t_s else None,
                )
            )
        return items
