"""Reusable Stage 00b plain-text and placeholder cleanup rules.

Re-exports the public API of the
:mod:`polmorfex.pipeline.text_cleanup` package.
"""

from polmorfex.pipeline.text_cleanup.cell_correction import CellCorrection
from polmorfex.pipeline.text_cleanup.constants import (
    ELLIPSIS_RE,
    EMPTY_PLACEHOLDERS_KEY,
    INDENT_RE,
    TEXT_CLEANUP_KEY,
    TEXT_CLEANUP_SPECS,
    WIKTIONARY_PLACEHOLDER_COLS,
    ZERO_WIDTH_RE,
)
from polmorfex.pipeline.text_cleanup.functions import (
    clean_text_row,
    clear_placeholders,
)
from polmorfex.pipeline.text_cleanup.text_cleanup_spec import TextCleanupSpec
from polmorfex.pipeline.text_cleanup.text_cleanup_stats import (
    TextCleanupStats,
)

__all__ = [
    "ELLIPSIS_RE",
    "EMPTY_PLACEHOLDERS_KEY",
    "INDENT_RE",
    "TEXT_CLEANUP_KEY",
    "TEXT_CLEANUP_SPECS",
    "WIKTIONARY_PLACEHOLDER_COLS",
    "ZERO_WIDTH_RE",
    "CellCorrection",
    "TextCleanupSpec",
    "TextCleanupStats",
    "clean_text_row",
    "clear_placeholders",
]
