"""Reusable Stage 00b plain-text and placeholder cleanup rules."""

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping

EMPTY_PLACEHOLDERS_KEY = "empty_placeholders"
TEXT_CLEANUP_KEY = "text_cleanup"

_LEADING_ELLIPSIS_RE = re.compile(r"^…\s*")
_WIKTIONARY_PLACEHOLDER_COLS: tuple[str, ...] = (
    "variants",
    "meaning_en",
    "meaning_pl",
    "source_languages",
    "etymology_pl",
    "examples",
)


@dataclass(frozen=True, slots=True)
class TextCleanupSpec:
    """Declarative text normalization rules for one Stage 00b source."""

    placeholder: str = ""
    placeholder_columns: tuple[str, ...] = ()
    leading_ellipsis_columns: tuple[str, ...] = ()
    noted_prefixes: tuple[tuple[str, str, str], ...] = ()


TEXT_CLEANUP_SPECS: dict[str, TextCleanupSpec] = {
    "wiktionary_prefixes": TextCleanupSpec(
        placeholder="-",
        placeholder_columns=_WIKTIONARY_PLACEHOLDER_COLS,
        leading_ellipsis_columns=("meaning_pl",),
    ),
    "wiktionary_suffixes": TextCleanupSpec(
        placeholder="-",
        placeholder_columns=_WIKTIONARY_PLACEHOLDER_COLS,
        leading_ellipsis_columns=("meaning_pl",),
        noted_prefixes=(("etymology_pl", "< (1.2) ", "broken_ety_1_2"),),
    ),
}


@dataclass(slots=True)
class TextCleanupStats:
    """Accumulated counters for Stage 00b text normalization."""

    placeholders_cleared: int = 0
    leading_ellipsis_stripped: int = 0
    noted_prefixes: dict[str, int] = field(default_factory=dict)

    def merge(self, other: TextCleanupStats) -> None:
        """Add counters from ``other`` into ``self``."""
        self.placeholders_cleared += other.placeholders_cleared
        self.leading_ellipsis_stripped += other.leading_ellipsis_stripped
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
        if self.leading_ellipsis_stripped:
            entry["leading_ellipsis_stripped"] = self.leading_ellipsis_stripped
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


def clean_text_row(
    row: Mapping[str, str],
    spec: TextCleanupSpec | None,
    part_cols: set[str],
) -> tuple[dict[str, str], TextCleanupStats]:
    """Apply plain-text normalization rules to active ``row`` cells."""
    stats = TextCleanupStats()
    if spec is None:
        return dict(row), stats
    updated = dict(row)
    for col in spec.leading_ellipsis_columns:
        if col not in part_cols:
            continue
        val = updated.get(col, "")
        if val.startswith("…"):
            updated[col] = _LEADING_ELLIPSIS_RE.sub("", val, count=1)
            stats.leading_ellipsis_stripped += 1
    for col, prefix, note_key in spec.noted_prefixes:
        if col not in part_cols:
            continue
        if updated.get(col, "").startswith(prefix):
            stats.noted_prefixes[note_key] = (
                stats.noted_prefixes.get(note_key, 0) + 1
            )
    return updated, stats
