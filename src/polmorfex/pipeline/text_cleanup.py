"""Reusable Stage 00b plain-text and placeholder cleanup rules."""

import json
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.core.source_registry import (
    SourceRegistry,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

EMPTY_PLACEHOLDERS_KEY = "empty_placeholders"
TEXT_CLEANUP_KEY = "text_cleanup"

# An ellipsis which starts a cell or one of its meanings.
_ELLIPSIS_RE = re.compile(r"(?<!\S)…\s*")
_ZERO_WIDTH_RE = re.compile(r"[\u200b\ufeff\xad]")
WIKTIONARY_PLACEHOLDER_COLS: tuple[str, ...] = (
    "variants",
    "meaning_en",
    "meaning_pl",
    "source_languages",
    "etymology_pl",
    "examples",
)


@dataclass(frozen=True, slots=True)
class CellCorrection:
    """An explicit fix of one cell, and where the new value is from."""

    key: str
    column: str
    old: str
    new: str
    source: str


@dataclass(frozen=True, slots=True)
class TextCleanupSpec:
    """Declarative text normalization rules for one Stage 00b source."""

    placeholder: str = ""
    placeholder_columns: tuple[str, ...] = ()
    ellipsis_columns: tuple[str, ...] = ()
    correction_key: str = ""
    corrections: tuple[CellCorrection, ...] = ()
    strip_zero_width: bool = False
    normalize_newlines: bool = False
    strip_plain_columns: tuple[str, ...] = ()
    strip_nested_json_columns: tuple[str, ...] = ()
    noted_prefixes: tuple[tuple[str, str, str], ...] = ()


TEXT_CLEANUP_SPECS: SourceRegistry[TextCleanupSpec] = SourceRegistry(
    "TEXT_CLEANUP_SPECS",
    {},
)


@dataclass(slots=True)
class TextCleanupStats:
    """Accumulated counters for Stage 00b text normalization."""

    placeholders_cleared: int = 0
    corrections_applied: int = 0
    leading_ellipsis_stripped: int = 0
    inner_ellipsis_stripped: int = 0
    zero_width_cleaned_cells: int = 0
    newlines_normalized_cells: int = 0
    stripped_values: dict[str, int] = field(default_factory=dict)
    noted_prefixes: dict[str, int] = field(default_factory=dict)

    def merge(self, other: TextCleanupStats) -> None:
        """Add counters from ``other`` into ``self``."""
        self.placeholders_cleared += other.placeholders_cleared
        self.corrections_applied += other.corrections_applied
        self.leading_ellipsis_stripped += other.leading_ellipsis_stripped
        self.inner_ellipsis_stripped += other.inner_ellipsis_stripped
        self.zero_width_cleaned_cells += other.zero_width_cleaned_cells
        self.newlines_normalized_cells += other.newlines_normalized_cells
        for key, count in other.stripped_values.items():
            self.stripped_values[key] = (
                self.stripped_values.get(key, 0) + count
            )
        for key, count in other.noted_prefixes.items():
            self.noted_prefixes[key] = self.noted_prefixes.get(key, 0) + count

    def apply_summary(
        self,
        summary: dict[str, Any],
        spec: TextCleanupSpec,
        part_cols: set[str],
    ) -> None:
        """Attach placeholder and text-cleanup metadata to summary."""
        ph_cols = [c for c in spec.placeholder_columns if c in part_cols]
        if spec.placeholder and ph_cols:
            summary[EMPTY_PLACEHOLDERS_KEY] = {
                "placeholder": spec.placeholder,
                "columns": ph_cols,
                "replaced_cells": self.placeholders_cleared,
            }
        entry: dict[str, Any] = {}
        if self.corrections_applied:
            entry["corrections_applied"] = self.corrections_applied
        if self.leading_ellipsis_stripped:
            entry["leading_ellipsis_stripped"] = self.leading_ellipsis_stripped
        if self.inner_ellipsis_stripped:
            entry["inner_ellipsis_stripped"] = self.inner_ellipsis_stripped
        if self.zero_width_cleaned_cells:
            entry["zero_width_cleaned_cells"] = self.zero_width_cleaned_cells
        if self.newlines_normalized_cells:
            entry["newlines_normalized_cells"] = self.newlines_normalized_cells
        if self.stripped_values:
            entry["stripped_values"] = dict(
                sorted(self.stripped_values.items())
            )
        if self.noted_prefixes:
            entry["kept_notes"] = dict(sorted(self.noted_prefixes.items()))
        if entry:
            summary[TEXT_CLEANUP_KEY] = entry


def clear_placeholders(
    row: Mapping[str, str], spec: TextCleanupSpec | None
) -> tuple[dict[str, str], int]:
    """Replace exact placeholder cells with ``""`` per ``spec``."""
    if spec is None or not spec.placeholder:
        return dict(row), 0
    updated = dict(row)
    cleared = 0
    for col in spec.placeholder_columns:
        if updated.get(col) == spec.placeholder:
            updated[col] = ""
            cleared += 1
    return updated, cleared


def _clean_json_strings(
    value: object, *, strip_zw: bool, norm_nl: bool
) -> tuple[object, bool, bool]:
    """Recursively clean strings inside a decoded JSON value."""
    if isinstance(value, str):
        updated = value
        zw_changed = False
        nl_changed = False
        if strip_zw:
            cleaned = _ZERO_WIDTH_RE.sub("", updated)
            if cleaned != updated:
                updated = cleaned
                zw_changed = True
        if norm_nl and "\r" in updated:
            updated = updated.replace("\r\n", "\n").replace("\r", "\n")
            nl_changed = True
        return updated, zw_changed, nl_changed
    if isinstance(value, list):
        items: list[object] = []
        any_zw = False
        any_nl = False
        for item in value:
            c_item, zw_c, nl_c = _clean_json_strings(
                item, strip_zw=strip_zw, norm_nl=norm_nl
            )
            items.append(c_item)
            any_zw |= zw_c
            any_nl |= nl_c
        return items, any_zw, any_nl
    if isinstance(value, dict):
        out: dict[str, object] = {}
        any_zw = False
        any_nl = False
        for key, item in value.items():
            c_item, zw_c, nl_c = _clean_json_strings(
                item, strip_zw=strip_zw, norm_nl=norm_nl
            )
            out[key] = c_item
            any_zw |= zw_c
            any_nl |= nl_c
        return out, any_zw, any_nl
    return value, False, False


def _apply_char_cleanup(
    updated: dict[str, str],
    spec: TextCleanupSpec,
    part_cols: set[str],
    jcols: set[str],
    stats: TextCleanupStats,
) -> None:
    """Strip zero-width chars and normalize newlines in ``updated``."""
    for col in part_cols:
        val = updated.get(col, "")
        if not val:
            continue
        is_json = col in jcols or val.startswith(('"', "[", "{"))
        target: object = json.loads(val) if is_json else val
        cleaned, zw_c, nl_c = _clean_json_strings(
            target,
            strip_zw=spec.strip_zero_width,
            norm_nl=spec.normalize_newlines,
        )
        if zw_c or nl_c:
            text = cleaned if isinstance(cleaned, str) else repr(cleaned)
            updated[col] = json_text(cleaned) if is_json else text
            stats.zero_width_cleaned_cells += int(zw_c)
            stats.newlines_normalized_cells += int(nl_c)


def _strip_nested_strings(value: object) -> tuple[object, int]:
    """Recursively ``.strip()`` strings inside nested JSON lists."""
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned, int(cleaned != value)
    if isinstance(value, list):
        out: list[object] = []
        total = 0
        for item in value:
            c_item, count = _strip_nested_strings(item)
            out.append(c_item)
            total += count
        return out, total
    return value, 0


def _apply_strip_cleanup(
    updated: dict[str, str],
    spec: TextCleanupSpec,
    part_cols: set[str],
    stats: TextCleanupStats,
) -> None:
    """Trim leading/trailing whitespace in configured columns."""
    for col in spec.strip_plain_columns:
        if col not in part_cols:
            continue
        val = updated.get(col, "")
        cleaned = val.strip()
        if cleaned != val:
            updated[col] = cleaned
            stats.stripped_values[col] = stats.stripped_values.get(col, 0) + 1
    for col in spec.strip_nested_json_columns:
        if col not in part_cols:
            continue
        val = updated.get(col, "")
        if not val:
            continue
        cleaned_obj, count = _strip_nested_strings(json.loads(val))
        if count:
            updated[col] = json_text(cleaned_obj)
            stats.stripped_values[col] = (
                stats.stripped_values.get(col, 0) + count
            )


def _apply_corrections(
    updated: dict[str, str],
    spec: TextCleanupSpec,
    part_cols: set[str],
    stats: TextCleanupStats,
) -> None:
    """Fix the listed cells; fail if a cell is not the expected one."""
    key = updated.get(spec.correction_key, "")
    for fix in spec.corrections:
        if fix.key != key or fix.column not in part_cols:
            continue
        val = updated.get(fix.column, "")
        if val != fix.old:
            msg = (
                f"Correction of {fix.column!r} for {key!r} expects "
                f"{fix.old!r}, got {val!r}"
            )
            raise ValueError(msg)
        updated[fix.column] = fix.new
        stats.corrections_applied += 1


def _apply_ellipsis_cleanup(
    updated: dict[str, str],
    spec: TextCleanupSpec,
    part_cols: set[str],
    stats: TextCleanupStats,
) -> None:
    """Remove the ellipses which start a cell or a meaning."""
    for col in spec.ellipsis_columns:
        if col not in part_cols:
            continue
        val = updated.get(col, "")
        cleaned, count = _ELLIPSIS_RE.subn("", val)
        if not count:
            continue
        updated[col] = cleaned
        leading = int(val.startswith("…"))
        stats.leading_ellipsis_stripped += leading
        stats.inner_ellipsis_stripped += count - leading


def clean_text_row(
    row: Mapping[str, str],
    spec: TextCleanupSpec | None,
    part_cols: set[str],
    *,
    json_cols: set[str] | None = None,
) -> tuple[dict[str, str], TextCleanupStats]:
    """Apply plain-text normalization rules to active ``row`` cells."""
    stats = TextCleanupStats()
    if spec is None:
        return dict(row), stats
    updated = dict(row)
    _apply_corrections(updated, spec, part_cols, stats)
    _apply_ellipsis_cleanup(updated, spec, part_cols, stats)
    if spec.strip_zero_width or spec.normalize_newlines:
        _apply_char_cleanup(
            updated, spec, part_cols, json_cols or set(), stats
        )
    if spec.strip_plain_columns or spec.strip_nested_json_columns:
        _apply_strip_cleanup(updated, spec, part_cols, stats)
    for col, prefix, note_key in spec.noted_prefixes:
        if col not in part_cols:
            continue
        if updated.get(col, "").startswith(prefix):
            stats.noted_prefixes[note_key] = (
                stats.noted_prefixes.get(note_key, 0) + 1
            )
    return updated, stats
