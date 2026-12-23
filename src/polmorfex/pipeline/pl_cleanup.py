"""Stage 00b cleanup for Kaikki PL forms and etymology."""

import json
import re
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

PL_CLEANUP_SOURCES: SourceSet = SourceSet(
    "PL_CLEANUP_SOURCES", {"kaikki_plwiktionary"}
)
PL_FORMS_CLEANUP_KEY = "cleaned_forms"
PL_ETYMOLOGY_KEY = "etymology_tables"
PL_ETYMOLOGY_COLUMNS: tuple[str, str] = ("record_row", "text")
PL_ETYMOLOGY_JSON_COLUMNS: tuple[str, ...] = ("text",)
PL_ETYMOLOGY_LINK_COLUMNS: tuple[str, str, str] = (
    "record_row",
    "display",
    "target",
)
PL_ETYMOLOGY_LINK_JSON_COLUMNS: tuple[str, ...] = ("display", "target")
PL_ETYMOLOGY_LINK_EQUAL_MARKER = "="
PL_ETYMOLOGY_LINK_DEFAULT_SUFFIX = " (język polski)"

CITATION_SUFFIX = "^([potrzebne źródło])"
QUALIFIER_TAGS: dict[str, str] = {
    "przest.": "dated",
    "rzad.": "rare",
    "daw.": "archaic",
}
_QUAL_PREFIX_RE = re.compile(r"^(przest|rzad|daw)\.\s+(.+)$")
_SAFE_SLASH_RE = re.compile(
    r"^(\S+)(?:\s+/\s+(?:(?:przest|rzad|daw)\.\s+)?\S+)+$"
)
_MIN_SPLIT_PARTS = 2


@dataclass(slots=True)
class PlFormCleanupStats:
    """Counters for ``forms.form`` artifact cleanup in Kaikki PL."""

    citation_stripped: int = 0
    newline_split: int = 0
    slash_split: int = 0
    qualifier_tagged: int = 0
    added_entries: int = 0
    slash_complex_kept: int = 0
    slash_nospace_kept: int = 0
    parens_kept: int = 0

    def merge(self, other: PlFormCleanupStats) -> None:
        """Accumulate counters from ``other``."""
        self.citation_stripped += other.citation_stripped
        self.newline_split += other.newline_split
        self.slash_split += other.slash_split
        self.qualifier_tagged += other.qualifier_tagged
        self.added_entries += other.added_entries
        self.slash_complex_kept += other.slash_complex_kept
        self.slash_nospace_kept += other.slash_nospace_kept
        self.parens_kept += other.parens_kept

    def to_summary(self) -> dict[str, Any]:
        """Serialize counters for ``SUMMARY.yaml``."""
        return {
            "citation_stripped": self.citation_stripped,
            "newline_split": self.newline_split,
            "slash_split": self.slash_split,
            "qualifier_tagged": self.qualifier_tagged,
            "added_entries": self.added_entries,
            "kept_notes": {
                "slash_complex": self.slash_complex_kept,
                "slash_nospace": self.slash_nospace_kept,
                "parens": self.parens_kept,
            },
        }


def _strip_qualifier(text: str) -> tuple[str, str]:
    """Extract an unambiguous qualifier tag from a variant string."""
    match = _QUAL_PREFIX_RE.match(text)
    if match is None:
        return text, ""
    qual = f"{match.group(1)}."
    return match.group(2).strip(), QUALIFIER_TAGS[qual]


def _split_form_value(
    form: str, stats: PlFormCleanupStats
) -> list[tuple[str, str]]:
    """Return ``[(cleaned_form, extra_tag), ...]`` for one form."""
    if CITATION_SUFFIX in form:
        form = form.replace(CITATION_SUFFIX, "")
        stats.citation_stripped += 1
    if "\n" in form:
        raw_parts = [seg.strip().rstrip(",") for seg in form.split("\n")]
        parts = [seg for seg in raw_parts if seg]
        if len(parts) >= _MIN_SPLIT_PARTS:
            stats.newline_split += 1
            return [_strip_qualifier(seg) for seg in parts]
    if " / " in form:
        if _SAFE_SLASH_RE.match(form.strip()):
            parts = [seg.strip() for seg in form.split(" / ") if seg.strip()]
            if len(parts) >= _MIN_SPLIT_PARTS:
                stats.slash_split += 1
                return [_strip_qualifier(seg) for seg in parts]
        stats.slash_complex_kept += 1
    elif "/" in form:
        stats.slash_nospace_kept += 1
    if "(" in form or ")" in form:
        stats.parens_kept += 1
    return [(form, "")]


def _append_variant_tags(
    tags: object, extra_tag: str, stats: PlFormCleanupStats
) -> object:
    """Return tag list with ``extra_tag`` added when absent."""
    if not extra_tag:
        return tags
    stats.qualifier_tagged += 1
    base = list(tags) if isinstance(tags, list) else []
    if extra_tag not in base:
        base.append(extra_tag)
    return base


def clean_pl_forms_row(
    row: Mapping[str, str],
) -> tuple[dict[str, str], PlFormCleanupStats]:
    """Clean citation tags and split unambiguous variant forms."""
    stats = PlFormCleanupStats()
    forms_raw = row.get("forms.form", "")
    if not forms_raw:
        return dict(row), stats
    forms = cast("list[object]", json.loads(forms_raw))
    tags_raw = row.get("forms.tags", "")
    si_raw = row.get("forms.sense_index", "")
    tags_list = (
        cast("list[object]", json.loads(tags_raw))
        if tags_raw
        else [None] * len(forms)
    )
    si_list = (
        cast("list[object]", json.loads(si_raw))
        if si_raw
        else [None] * len(forms)
    )
    if not (len(forms) == len(tags_list) == len(si_list)):
        msg = "Unsynchronized list lengths in forms.*"
        raise ValueError(msg)

    out_forms: list[object] = []
    out_tags: list[object] = []
    out_si: list[object] = []
    changed = False
    for fm, tgs, si in zip(forms, tags_list, si_list, strict=True):
        variants = (
            _split_form_value(fm, stats) if isinstance(fm, str) else [(fm, "")]
        )
        if len(variants) == 1 and variants[0] == (fm, ""):
            out_forms.append(fm)
            out_tags.append(tgs)
            out_si.append(si)
            continue
        changed = True
        stats.added_entries += len(variants) - 1
        for text, extra_tag in variants:
            out_forms.append(text)
            out_si.append(si)
            out_tags.append(_append_variant_tags(tgs, extra_tag, stats))

    if not changed:
        return dict(row), stats
    updated = dict(row)
    updated["forms.form"] = json_text(out_forms)
    if tags_raw:
        updated["forms.tags"] = json_text(out_tags)
    if si_raw:
        updated["forms.sense_index"] = json_text(out_si)
    return updated, stats


def encode_pl_etymology_links(cell: str) -> list[tuple[str, str]]:
    """Encode ``etymology_links`` into ``(display, target)`` pairs."""
    if not cell or cell == "[]":
        return []
    items = json.loads(cell)
    if not isinstance(items, list):
        msg = f"Expected JSON list for etymology_links, got {cell!r}"
        raise TypeError(msg)
    rows: list[tuple[str, str]] = []
    for item in items:
        if (
            not isinstance(item, list)
            or len(item) != _MIN_SPLIT_PARTS
            or not all(isinstance(x, str) for x in item)
        ):
            msg = f"Unexpected etymology_links item: {item!r}"
            raise ValueError(msg)
        display, target = item
        default_target = (
            f"{display}#{display}{PL_ETYMOLOGY_LINK_DEFAULT_SUFFIX}"
        )
        if target == default_target:
            encoded_target = ""
        elif target == display:
            encoded_target = PL_ETYMOLOGY_LINK_EQUAL_MARKER
        else:
            encoded_target = json_text(target)
        rows.append((json_text(display), encoded_target))
    return rows


def _iter_pl_etymology_texts(path: Path) -> Iterator[tuple[int, str]]:
    """Stream ``(record_row, text_json)`` from ``etymology.tsv``."""
    for batch in read_tsv_batches_arrow(path, list(PL_ETYMOLOGY_COLUMNS)):
        rows = cast("list[str]", batch.column("record_row").to_pylist())
        texts = cast("list[str]", batch.column("text").to_pylist())
        for r_s, t_s in zip(rows, texts, strict=True):
            yield int(r_s), t_s


def _iter_pl_etymology_links(
    path: Path,
) -> Iterator[tuple[int, list[list[str]]]]:
    """Stream ``(record_row, [[display, target], ...])`` entries."""
    current_row: int | None = None
    items: list[list[str]] = []
    for batch in read_tsv_batches_arrow(path, list(PL_ETYMOLOGY_LINK_COLUMNS)):
        rows = cast("list[str]", batch.column("record_row").to_pylist())
        displays = cast("list[str]", batch.column("display").to_pylist())
        targets = cast("list[str]", batch.column("target").to_pylist())
        for r_s, d_s, t_s in zip(rows, displays, targets, strict=True):
            r_num = int(r_s)
            if current_row is not None and r_num != current_row:
                yield current_row, items
                items = []
            current_row = r_num
            display = str(json.loads(d_s))
            if not t_s:
                target = (
                    f"{display}#{display}{PL_ETYMOLOGY_LINK_DEFAULT_SUFFIX}"
                )
            elif t_s == PL_ETYMOLOGY_LINK_EQUAL_MARKER:
                target = display
            else:
                target = str(json.loads(t_s))
            items.append([display, target])
    if current_row is not None:
        yield current_row, items


class PlEtymologyMerger:
    """Stream Kaikki PL etymology TSVs back into row cells."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open streaming iterators for Kaikki PL etymology tables."""
        meta: Mapping[str, Any] | None = summary.get(PL_ETYMOLOGY_KEY)
        self._active = meta is not None
        self._text_stream: Iterator[tuple[int, str]] = iter(())
        self._text_head: tuple[int, str] | None = None
        self._link_stream: Iterator[tuple[int, list[list[str]]]] = iter(())
        self._link_head: tuple[int, list[list[str]]] | None = None
        if meta is None:
            return
        table_rel = str(summary["path"])
        text_meta: Mapping[str, Any] | None = meta.get("texts_file")
        if text_meta and text_meta.get("path"):
            text_path = resolve_dictionary_path(
                table_path, table_rel, str(text_meta["path"])
            )
            self._text_stream = _iter_pl_etymology_texts(text_path)
            self._text_head = next(self._text_stream, None)
        link_meta: Mapping[str, Any] | None = meta.get("links_file")
        if link_meta and link_meta.get("path"):
            link_path = resolve_dictionary_path(
                table_path, table_rel, str(link_meta["path"])
            )
            self._link_stream = _iter_pl_etymology_links(link_path)
            self._link_head = next(self._link_stream, None)

    @property
    def active(self) -> bool:
        """Return whether Kaikki PL etymology merging applies."""
        return self._active

    def merge_texts_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore ``etymology_texts`` cell at 1-based ``row_num``."""
        if not self._active:
            return
        if self._text_head is not None and self._text_head[0] == row_num:
            _, text_val = self._text_head
            cells["etymology_texts"] = text_val
            self._text_head = next(self._text_stream, None)
        else:
            cells["etymology_texts"] = ""

    def merge_links_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore ``etymology_links`` cell at 1-based ``row_num``."""
        if not self._active:
            return
        if self._link_head is not None and self._link_head[0] == row_num:
            _, links = self._link_head
            cells["etymology_links"] = json_text(links)
            self._link_head = next(self._link_stream, None)
        else:
            cells["etymology_links"] = ""
