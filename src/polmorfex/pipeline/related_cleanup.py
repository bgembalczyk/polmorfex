"""Normalization and extraction of Kaikki PL ``related.*`` columns."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import read_tsv_batches_arrow
from polmorfex.core.source_flags.registry import (
    SourceSet,
)
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.singleton_lists import json_text

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path

RELATED_KEY = "related_table"
RELATED_CLEANUP_SOURCES: SourceSet = SourceSet(
    "RELATED_CLEANUP_SOURCES", {"kaikki_plwiktionary"}
)
RELATED_SOURCE_COLUMNS: tuple[str, str, str] = (
    "related.word",
    "related.sense_index",
    "related.tags",
)
RELATED_COLUMNS: tuple[str, ...] = (
    "record_row",
    "word",
    "tags_id",
    "sense_index",
)
RELATED_JSON_COLUMNS: tuple[str, ...] = ("word",)
RELATED_TAGS_SCHEMA_COLUMNS: tuple[str, ...] = ("schema_id", "tags")
RELATED_TAGS_SCHEMA_JSON_COLUMNS: tuple[str, ...] = ("tags",)
RELATED_COLLOCATIONS_COLUMNS: tuple[str, ...] = (
    "record_row",
    "text",
    "sense_index",
)
RELATED_COLLOCATIONS_JSON_COLUMNS: tuple[str, ...] = ("text",)
DEFERRED_RELATED_COLLOCATIONS_COLUMNS: tuple[str, ...] = (
    "record_row",
    "text",
    "sense_index",
    "tags",
    "defer_reason",
    "defer_columns",
)
DEFERRED_RELATED_COLLOCATIONS_JSON_COLUMNS: tuple[str, ...] = ("text", "tags")
COLLOCATION_SENSE_INDEX_REASON = "unexpected_collocation_sense_index"
COLLOCATION_TAGS_REASON = "collocation_tags"
DEFERRED_COLLOCATION_TAG = '["no-singulative"]'
RELATED_EQUAL_SENSE_MARKER = "="
COLLOCATION_BULLET = "•"


@dataclass(frozen=True, slots=True)
class RelatedRow:
    """One normalized row of ``related.tsv``."""

    word: str
    tags_json: str
    sense_index_code: str

    def to_cells(self, record_row: int, tags_id: str) -> tuple[str, ...]:
        """Format this entry as a TSV row tuple."""
        return (
            str(record_row),
            json_text(self.word),
            tags_id,
            self.sense_index_code,
        )


@dataclass(frozen=True, slots=True)
class RelatedCollocationRow:
    """One collocation block with ``•`` split from ``related``."""

    text: str
    sense_index: str
    tags_json: str

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this active collocation row as a TSV tuple."""
        return (
            str(record_row),
            json_text(self.text),
            self.sense_index,
        )

    def to_deferred_cells(
        self, record_row: int, reason: str, cols: tuple[str, ...]
    ) -> tuple[str, ...]:
        """Format this deferred collocation row with metadata."""
        return (
            str(record_row),
            json_text(self.text),
            self.sense_index,
            self.tags_json,
            reason,
            ",".join(cols),
        )


def collocation_deferral(
    item: RelatedCollocationRow,
) -> tuple[str, tuple[str, ...]]:
    """Return ``(reason, columns)`` when a collocation must defer."""
    cols: list[str] = []
    if item.sense_index == "1":
        cols.append("sense_index")
    if item.tags_json == DEFERRED_COLLOCATION_TAG:
        cols.append("tags")
    elif item.tags_json:
        msg = f"Unexpected non-empty collocation tags: {item.tags_json!r}"
        raise ValueError(msg)
    if not cols:
        return "", ()
    reason = (
        COLLOCATION_SENSE_INDEX_REASON
        if "sense_index" in cols
        else COLLOCATION_TAGS_REASON
    )
    return reason, tuple(cols)


@dataclass(slots=True)
class RelatedNotes:
    """Counters for retained edge-case references in ``related``."""

    zob_prefix: int = 0
    por_prefix: int = 0
    self_references: int = 0


def _decode_sense_index(cell: str) -> str:
    """Decode ``senses.sense_index`` cell to a plain string."""
    if not cell or cell == "null":
        return ""
    value = json.loads(cell)
    return value if isinstance(value, str) else ""


def extract_related_rows(
    row: Mapping[str, str],
) -> tuple[list[RelatedRow], list[RelatedCollocationRow], RelatedNotes]:
    """Split ``related.*`` into clean and collocation rows."""
    words_raw = row.get("related.word", "")
    if not words_raw:
        return [], [], RelatedNotes()
    words = cast("list[object]", json.loads(words_raw))
    si_raw = row.get("related.sense_index", "")
    tags_raw = row.get("related.tags", "")
    sense_indices = (
        cast("list[object]", json.loads(si_raw))
        if si_raw
        else [None] * len(words)
    )
    tags_list = (
        cast("list[object]", json.loads(tags_raw))
        if tags_raw
        else [None] * len(words)
    )
    if not (len(words) == len(sense_indices) == len(tags_list)):
        msg = "Unsynchronized list lengths in related.*"
        raise ValueError(msg)
    row_sense = _decode_sense_index(row.get("senses.sense_index", ""))
    headword_raw = row.get("word", "")
    headword = str(json.loads(headword_raw)) if headword_raw else ""

    related: list[RelatedRow] = []
    collocations: list[RelatedCollocationRow] = []
    notes = RelatedNotes()
    for word_val, si_val, tag_val in zip(
        words, sense_indices, tags_list, strict=True
    ):
        word = "" if word_val is None else str(word_val)
        tags_json = "" if tag_val is None else json_text(tag_val)
        if COLLOCATION_BULLET in word:
            collocations.append(
                RelatedCollocationRow(
                    text=word,
                    sense_index="" if si_val is None else str(si_val),
                    tags_json=tags_json,
                )
            )
            continue
        if word.startswith("zob. "):
            notes.zob_prefix += 1
        elif word.startswith("por. "):
            notes.por_prefix += 1
        if headword and word == headword:
            notes.self_references += 1
        if si_val is None:
            si_code = ""
        elif row_sense and str(si_val) == row_sense:
            si_code = RELATED_EQUAL_SENSE_MARKER
        else:
            si_code = str(si_val)
        related.append(
            RelatedRow(
                word=word,
                tags_json=tags_json,
                sense_index_code=si_code,
            )
        )
    return related, collocations, notes


def _iter_related_groups(
    path: Path,
) -> Iterator[tuple[int, list[tuple[str, str, str]]]]:
    """Stream ``(record_row, [(word_json, tags_id, si_code), ...])``."""
    current_row: int | None = None
    items: list[tuple[str, str, str]] = []
    for batch in read_tsv_batches_arrow(path, list(RELATED_COLUMNS)):
        row_nums = cast("list[str]", batch.column("record_row").to_pylist())
        words = cast("list[str]", batch.column("word").to_pylist())
        tags_ids = cast("list[str]", batch.column("tags_id").to_pylist())
        si_codes = cast("list[str]", batch.column("sense_index").to_pylist())
        for r_s, w_s, t_s, s_s in zip(
            row_nums, words, tags_ids, si_codes, strict=True
        ):
            r_num = int(r_s)
            if current_row is not None and r_num != current_row:
                yield current_row, items
                items = []
            current_row = r_num
            items.append((w_s, t_s, s_s))
    if current_row is not None:
        yield current_row, items


def _load_related_tags(path: Path) -> dict[str, object]:
    """Load ``related_tags_schemas.tsv`` into a lookup dictionary."""
    lookup: dict[str, object] = {}
    for batch in read_tsv_batches_arrow(
        path, list(RELATED_TAGS_SCHEMA_COLUMNS)
    ):
        ids = cast("list[str]", batch.column("schema_id").to_pylist())
        vals = cast("list[str]", batch.column("tags").to_pylist())
        for sid, val in zip(ids, vals, strict=True):
            lookup[sid] = json.loads(val)
    return lookup


class RelatedMerger:
    """Stream ``related.tsv`` back into ``related.*`` cells."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open streaming iterator and load tags schema dictionary."""
        meta: Mapping[str, Any] | None = summary.get(RELATED_KEY)
        self._active = meta is not None
        self._stream: Iterator[tuple[int, list[tuple[str, str, str]]]] = iter(
            ()
        )
        self._head: tuple[int, list[tuple[str, str, str]]] | None = None
        self._tags: dict[str, object] = {}
        self._marker = RELATED_EQUAL_SENSE_MARKER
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
            self._tags = _load_related_tags(tags_path)
        if meta.get("path"):
            rel_path = resolve_dictionary_path(
                table_path, table_rel, str(meta["path"])
            )
            self._stream = _iter_related_groups(rel_path)
            self._head = next(self._stream, None)

    @property
    def active(self) -> bool:
        """Return whether normalized ``related`` merging applies."""
        return self._active

    def _row_sense_index(self, cells: Mapping[str, str]) -> str:
        """Return decoded ``senses.sense_index`` scalar."""
        raw = cells.get("senses.sense_index", "")
        if not raw or raw == "null":
            return ""
        parsed = json.loads(raw)
        if isinstance(parsed, list) and len(parsed) == 1:
            return "" if parsed[0] is None else str(parsed[0])
        return str(parsed) if isinstance(parsed, str) else ""

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore ``related.*`` cells at 1-based ``row_num``."""
        if not self._active:
            return
        if self._head is None or self._head[0] != row_num:
            for col in RELATED_SOURCE_COLUMNS:
                cells[col] = ""
            return
        _, items = self._head
        self._head = next(self._stream, None)
        row_si = self._row_sense_index(cells)
        words: list[object] = []
        sense_indices: list[object] = []
        tags_list: list[object] = []
        for w_s, t_s, s_s in items:
            words.append(json.loads(w_s))
            if not s_s:
                sense_indices.append(None)
            elif s_s == self._marker:
                sense_indices.append(row_si)
            else:
                sense_indices.append(s_s)
            tags_list.append(self._tags[t_s] if t_s else None)
        cells["related.word"] = json_text(words)
        cells["related.sense_index"] = json_text(sense_indices)
        cells["related.tags"] = json_text(tags_list)
