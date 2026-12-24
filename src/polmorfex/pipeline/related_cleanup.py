"""Normalization and extraction of Kaikki PL ``related.*`` columns."""

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.core.source_registry import (
    SourceSet,
)
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.pl_cleanup import PlDeferred
from polmorfex.pipeline.sense_coverage import decode_sense

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path

RELATED_KEY = "related_table"
RELATED_CLEANUP_SOURCES: SourceSet = SourceSet(
    "RELATED_CLEANUP_SOURCES", set()
)
RELATED_SOURCE_COLUMNS: tuple[str, str, str] = (
    "related.word",
    "related.sense_index",
    "related.tags",
)
RELATED_COLUMNS: tuple[str, ...] = (
    "record_row",
    "relation",
    "word",
    "tags_id",
    "sense_index",
)
RELATED_JSON_COLUMNS: tuple[str, ...] = ("word",)
RELATED_PHRASES_COLUMNS: tuple[str, ...] = (
    "record_row",
    "word",
    "sense_index",
)
RELATED_REPEATS_COLUMNS: tuple[str, ...] = ("record_row", "source_row")
RELATION_LABELS = ("forma żeńska", "forma męska")
# The reader keeps the lists of one headword; this bounds how far
# back a repeated list may point.
MAX_REPEAT_DISTANCE = 5
RELATED_TAGS_SCHEMA_COLUMNS: tuple[str, ...] = ("schema_id", "tags")
RELATED_TAGS_SCHEMA_JSON_COLUMNS: tuple[str, ...] = ("tags",)
RELATED_COLLOCATIONS_COLUMNS: tuple[str, ...] = (
    "record_row",
    "template_id",
    "form",
)
RELATED_COLLOCATIONS_JSON_COLUMNS: tuple[str, ...] = ("form",)
COLLOCATION_TEMPLATES_COLUMNS: tuple[str, ...] = ("template_id", "template")
COLLOCATION_TEMPLATES_JSON_COLUMNS: tuple[str, ...] = ("template",)
COLLOCATION_SEPARATOR = " • "
COLLOCATION_SLOT = "{}"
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
ELLIPSIS_REASON = "ellipsis"
TRUNCATED_REASON = "truncated"
CROSS_REFERENCE_REASON = "cross_reference"
CITATION_REASON = "citation"
_CROSS_REFERENCES = ("zob.", "por.", "zobacz też", "zobacz słowa")


def related_defer_reason(word: str) -> str:
    """Return why a related word is broken, or an empty string."""
    if "…" in word or word == "...":
        return ELLIPSIS_REASON
    if (
        word.count("(") != word.count(")")
        or (word[:1] == "(" and word[1:2].isdigit())
        or word.startswith((",", "/"))
        or word.endswith((",", "/", "=", " +"))
    ):
        return TRUNCATED_REASON
    if word.startswith(_CROSS_REFERENCES):
        return CROSS_REFERENCE_REASON
    if "^(" in word:
        return CITATION_REASON
    return ""


@dataclass(frozen=True, slots=True)
class RelatedRow:
    """One normalized row of ``related.tsv``."""

    relation: str
    word: str
    tags_json: str
    sense_index_code: str

    def to_cells(self, record_row: int, tags_id: str) -> tuple[str, ...]:
        """Format this entry as a TSV row tuple."""
        return (
            str(record_row),
            self.relation,
            json_text(self.word),
            tags_id,
            self.sense_index_code,
        )


@dataclass(frozen=True, slots=True)
class RelatedPhrase:
    """One untagged phrase of ``related_phrases.tsv``."""

    word: str
    sense_index_code: str

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this phrase as a TSV row tuple."""
        return (str(record_row), json_text(self.word), self.sense_index_code)


@dataclass(frozen=True, slots=True)
class RelatedCollocationRow:
    """One collocation block with ``•`` split from ``related``."""

    text: str
    sense_index: str
    tags_json: str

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
    row_sense: str,
) -> tuple[str, tuple[str, ...]]:
    """Return ``(reason, columns)`` when a collocation must defer."""
    cols: list[str] = []
    if item.sense_index != row_sense:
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


def collocation_pattern(words: list[str]) -> re.Pattern[str]:
    """Match any of ``words`` as a whole word, the longest first."""
    ordered = sorted(set(words) - {""}, key=lambda word: (-len(word), word))
    alternatives = "|".join(map(re.escape, ordered))
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)")


def collocation_template(
    fragment: str, headword: str, pattern: re.Pattern[str]
) -> tuple[str, str]:
    """Return ``(template, form)`` of one collocation fragment.

    The word found becomes ``{}`` if the fragment has only one form of
    the record. An empty ``form`` stands for the headword.
    """
    if COLLOCATION_SLOT in fragment:
        msg = f"Collocation contains {COLLOCATION_SLOT}: {fragment!r}"
        raise ValueError(msg)
    found = set(pattern.findall(fragment))
    if len(found) != 1:
        return fragment, ""
    word = found.pop()
    template = pattern.sub(COLLOCATION_SLOT, fragment)
    return template, "" if word == headword else word


def restore_collocations(
    rows: list[tuple[str, str]],
    templates: Mapping[str, str],
    headword: str,
) -> list[str]:
    """Rebuild the collocation blocks of one record.

    ``rows`` are the ``(template_id, form)`` rows of the record; a row
    without a template starts the next block.
    """
    blocks: list[list[str]] = [[]]
    for template_id, form_json in rows:
        if not template_id:
            blocks.append([])
            continue
        form = json.loads(form_json) if form_json else headword
        template = templates[template_id]
        blocks[-1].append(template.replace(COLLOCATION_SLOT, form))
    return [COLLOCATION_SEPARATOR.join(block) for block in blocks]


@dataclass(slots=True)
class RelatedNotes:
    """Counters for retained edge-case references in ``related``."""

    self_references: int = 0


@dataclass(slots=True)
class RelatedSplit:
    """The parts into which the ``related.*`` cells of a row split."""

    related: list[RelatedRow]
    phrases: list[RelatedPhrase]
    poorer: int
    collocations: list[RelatedCollocationRow]
    deferred: list[PlDeferred]
    notes: RelatedNotes
    key: str = ""


def extract_related_rows(row: Mapping[str, str]) -> RelatedSplit:
    """Split ``related.*`` into clean, collocation and broken rows."""
    words_raw = row.get("related.word", "")
    if not words_raw:
        return RelatedSplit([], [], 0, [], [], RelatedNotes())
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
    row_sense = decode_sense(row.get("senses.sense_index", ""))
    headword_raw = row.get("word", "")
    headword_val = json.loads(headword_raw) if headword_raw else None
    headword = headword_val if isinstance(headword_val, str) else ""

    items: list[tuple[str, object, object]] = []
    collocations: list[RelatedCollocationRow] = []
    deferred: list[PlDeferred] = []
    notes = RelatedNotes()
    for word_val, si_val, tag_val in zip(
        words, sense_indices, tags_list, strict=True
    ):
        word = word_val if isinstance(word_val, str) else ""
        if COLLOCATION_BULLET in word:
            collocations.append(
                RelatedCollocationRow(
                    text=word,
                    sense_index=si_val if isinstance(si_val, str) else "",
                    tags_json="" if tag_val is None else json_text(tag_val),
                )
            )
        elif reason := related_defer_reason(word):
            deferred.append(
                PlDeferred(
                    "related",
                    (word, si_val, tag_val),
                    reason,
                    "related.word",
                )
            )
        else:
            if headword and word == headword:
                notes.self_references += 1
            items.append((word, si_val, tag_val))

    kept = drop_poorer_duplicates(items)
    related, phrases = _encode_related(kept, row_sense)
    return RelatedSplit(
        related,
        phrases,
        len(items) - len(kept),
        collocations,
        deferred,
        notes,
        json_text([item for item in kept if not _is_phrase(item)]),
    )


def _is_phrase(item: tuple[str, object, object]) -> bool:
    """Tell whether an entry is an untagged phrase with a sense."""
    _, sense, tags = item
    return tags is None and isinstance(sense, str) and bool(sense)


def _encode_related(
    kept: list[tuple[str, object, object]], row_sense: str
) -> tuple[list[RelatedRow], list[RelatedPhrase]]:
    """Split related words into table rows and untagged phrases."""
    related: list[RelatedRow] = []
    phrases: list[RelatedPhrase] = []
    for word, si_val, tag_val in kept:
        si_text = si_val if isinstance(si_val, str) else ""
        if si_val is None:
            si_code = ""
        elif row_sense and si_text == row_sense:
            si_code = RELATED_EQUAL_SENSE_MARKER
        else:
            si_code = si_text
        if _is_phrase((word, si_val, tag_val)):
            code = "" if si_code == RELATED_EQUAL_SENSE_MARKER else si_code
            phrases.append(RelatedPhrase(word, code))
            continue
        relation, rest = split_relation(word)
        related.append(
            RelatedRow(
                relation=relation,
                word=rest,
                tags_json="" if tag_val is None else json_text(tag_val),
                sense_index_code=si_code,
            )
        )
    return related, phrases


def drop_poorer_duplicates(
    items: list[tuple[str, object, object]],
) -> list[tuple[str, object, object]]:
    """Drop entries whose tags another entry of the word contains."""
    tag_sets: dict[str, list[set[str]]] = {}
    keys: list[tuple[str, set[str]]] = []
    for word, sense, tags in items:
        key = json_text([word, sense])
        tag_set = (
            {str(tag) for tag in tags} if isinstance(tags, list) else set()
        )
        tag_sets.setdefault(key, []).append(tag_set)
        keys.append((key, tag_set))
    return [
        item
        for item, (key, tags) in zip(items, keys, strict=True)
        if not any(tags < other for other in tag_sets[key])
    ]


def split_relation(word: str) -> tuple[str, str]:
    """Split a leading relation label off a related word."""
    for label in RELATION_LABELS:
        if word.startswith(f"{label} "):
            return label, word.removeprefix(f"{label} ")
    return "", word


def _iter_groups(
    path: Path, columns: tuple[str, ...]
) -> Iterator[tuple[int, list[tuple[str, ...]]]]:
    """Stream the rows of ``path`` grouped by ``record_row``."""
    current_row: int | None = None
    items: list[tuple[str, ...]] = []
    for batch in read_tsv_batches_arrow(path, list(columns)):
        cells = [str_column(batch, name) for name in columns]
        for r_s, *values in zip(*cells, strict=True):
            r_num = int(r_s)
            if current_row is not None and r_num != current_row:
                yield current_row, items
                items = []
            current_row = r_num
            items.append(tuple(values))
    if current_row is not None:
        yield current_row, items


class _GroupStream:
    """Hand out the groups of a sidecar table row by row."""

    def __init__(
        self, groups: Iterator[tuple[int, list[tuple[str, ...]]]]
    ) -> None:
        """Read the first group of ``groups``."""
        self._groups = groups
        self._head = next(groups, None)

    def take(self, row_num: int) -> list[tuple[str, ...]]:
        """Return the rows of 1-based ``row_num``."""
        if self._head is None or self._head[0] != row_num:
            return []
        items = self._head[1]
        self._head = next(self._groups, None)
        return items


def _load_related_tags(path: Path) -> dict[str, object]:
    """Load ``related_tags_schemas.tsv`` into a lookup dictionary."""
    lookup: dict[str, object] = {}
    for batch in read_tsv_batches_arrow(
        path, list(RELATED_TAGS_SCHEMA_COLUMNS)
    ):
        ids = str_column(batch, "schema_id")
        vals = str_column(batch, "tags")
        for sid, val in zip(ids, vals, strict=True):
            lookup[sid] = json.loads(val)
    return lookup


class RelatedMerger:
    """Stream the related tables back into ``related.*`` cells."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open the streams and load the tags schema dictionary."""
        meta: Mapping[str, Any] | None = summary.get(RELATED_KEY)
        self._active = meta is not None
        self._tags: dict[str, object] = {}
        self._marker = RELATED_EQUAL_SENSE_MARKER
        self._headword = ""
        self._lists: dict[int, list[tuple[object, object, object]]] = {}
        empty: Iterator[tuple[int, list[tuple[str, ...]]]] = iter(())
        self._related = self._phrases = self._repeats = _GroupStream(empty)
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

        def stream(
            entry: Mapping[str, Any] | None, columns: tuple[str, ...]
        ) -> _GroupStream:
            if not entry or not entry.get("path"):
                return _GroupStream(iter(()))
            path = resolve_dictionary_path(
                table_path, table_rel, str(entry["path"])
            )
            return _GroupStream(_iter_groups(path, columns))

        self._related = stream(meta, RELATED_COLUMNS)
        self._phrases = stream(
            meta.get("phrases_file"), RELATED_PHRASES_COLUMNS
        )
        self._repeats = stream(
            meta.get("repeats_file"), RELATED_REPEATS_COLUMNS
        )

    @property
    def active(self) -> bool:
        """Return whether normalized ``related`` merging applies."""
        return self._active

    @staticmethod
    def _row_sense_index(cells: Mapping[str, str]) -> str:
        """Return decoded ``senses.sense_index`` scalar."""
        return decode_sense(cells.get("senses.sense_index", ""))

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore ``related.*`` cells at 1-based ``row_num``."""
        if not self._active:
            return
        headword = cells.get("word", "")
        if headword != self._headword:
            self._headword = headword
            self._lists.clear()
        row_si = self._row_sense_index(cells)
        items: list[tuple[object, object, object]] = [
            (json.loads(word), sense or row_si, None)
            for word, sense in self._phrases.take(row_num)
        ]
        if repeat := self._repeats.take(row_num):
            items += self._lists[int(repeat[0][0])]
        else:
            self._lists[row_num] = self._related_items(row_num, row_si)
            items += self._lists[row_num]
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
