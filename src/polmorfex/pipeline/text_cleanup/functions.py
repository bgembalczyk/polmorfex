"""Functions of the text-cleanup package."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.io import json_text
from polmorfex.pipeline.text_cleanup.constants import (
    ELLIPSIS_RE,
    INDENT_RE,
    ZERO_WIDTH_RE,
)
from polmorfex.pipeline.text_cleanup.result_types import (
    CleanedTextRow,
    PlaceholderCleared,
)
from polmorfex.pipeline.text_cleanup.text_cleanup_stats import (
    TextCleanupStats,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.text_cleanup.text_cleanup_spec import (
        TextCleanupSpec,
    )


def clear_placeholders(
    row: Mapping[str, str], spec: TextCleanupSpec | None
) -> PlaceholderCleared:
    """Replace exact placeholder cells with ``""`` per ``spec``."""
    if spec is None or not spec.placeholder:
        return PlaceholderCleared(dict(row), 0)
    updated = dict(row)
    cleared = 0
    for col in spec.placeholder_columns:
        if updated.get(col) == spec.placeholder:
            updated[col] = ""
            cleared += 1
    return PlaceholderCleared(updated, cleared)


def clean_json_strings(
    value: object, *, strip_zw: bool, norm_nl: bool
) -> tuple[object, bool, bool]:
    """Recursively clean strings inside a decoded JSON value."""
    if isinstance(value, str):
        updated = value
        zw_changed = False
        nl_changed = False
        if strip_zw:
            cleaned = ZERO_WIDTH_RE.sub("", updated)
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
            c_item, zw_c, nl_c = clean_json_strings(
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
            c_item, zw_c, nl_c = clean_json_strings(
                item, strip_zw=strip_zw, norm_nl=norm_nl
            )
            out[key] = c_item
            any_zw |= zw_c
            any_nl |= nl_c
        return out, any_zw, any_nl
    return value, False, False


def apply_char_cleanup(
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
        cleaned, zw_c, nl_c = clean_json_strings(
            target,
            strip_zw=spec.strip_zero_width,
            norm_nl=spec.normalize_newlines,
        )
        if zw_c or nl_c:
            text = cleaned if isinstance(cleaned, str) else repr(cleaned)
            updated[col] = json_text(cleaned) if is_json else text
            stats.zero_width_cleaned_cells += int(zw_c)
            stats.newlines_normalized_cells += int(nl_c)


def strip_nested_strings(value: object) -> tuple[object, int]:
    """Recursively ``.strip()`` strings inside nested JSON lists."""
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned, int(cleaned != value)
    if isinstance(value, list):
        out: list[object] = []
        total = 0
        for item in value:
            c_item, count = strip_nested_strings(item)
            out.append(c_item)
            total += count
        return out, total
    return value, 0


def apply_strip_cleanup(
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
        cleaned_obj, count = strip_nested_strings(json.loads(val))
        if count:
            updated[col] = json_text(cleaned_obj)
            stats.stripped_values[col] = (
                stats.stripped_values.get(col, 0) + count
            )


def apply_corrections(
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


def apply_ellipsis_cleanup(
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
        cleaned, count = ELLIPSIS_RE.subn("", val)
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
) -> CleanedTextRow:
    """Apply plain-text normalization rules to active ``row`` cells."""
    stats = TextCleanupStats()
    if spec is None:
        return CleanedTextRow(dict(row), stats)
    updated = dict(row)
    apply_corrections(updated, spec, part_cols, stats)
    apply_ellipsis_cleanup(updated, spec, part_cols, stats)
    if spec.strip_zero_width or spec.normalize_newlines:
        apply_char_cleanup(updated, spec, part_cols, json_cols or set(), stats)
    if spec.strip_plain_columns or spec.strip_nested_json_columns:
        apply_strip_cleanup(updated, spec, part_cols, stats)
    for col in spec.indent_columns:
        if col in part_cols and col in updated:
            updated[col], count = INDENT_RE.subn("", updated[col])
            stats.indent_markers_stripped += count
    return CleanedTextRow(updated, stats)
