"""Constants of the text-cleanup package."""

import re
from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.text_cleanup.text_cleanup_spec import (
        TextCleanupSpec,
    )

EMPTY_PLACEHOLDERS_KEY = "empty_placeholders"
TEXT_CLEANUP_KEY = "text_cleanup"

# An ellipsis which starts a cell or one of its meanings.
ELLIPSIS_RE = re.compile(r"(?<!\S)…\s*")
# The wiki indent before the number of a meaning.
INDENT_RE = re.compile(r":: (?=\()")
ZERO_WIDTH_RE = re.compile(r"[\u200b\ufeff\xad]")
WIKTIONARY_PLACEHOLDER_COLS: tuple[str, ...] = (
    "variants",
    "meaning_en",
    "meaning_pl",
    "source_languages",
    "etymology_pl",
    "examples",
)

TEXT_CLEANUP_SPECS: SourceRegistry[TextCleanupSpec] = SourceRegistry(
    "TEXT_CLEANUP_SPECS",
    {},
)

__all__ = [
    "ELLIPSIS_RE",
    "EMPTY_PLACEHOLDERS_KEY",
    "INDENT_RE",
    "TEXT_CLEANUP_KEY",
    "TEXT_CLEANUP_SPECS",
    "WIKTIONARY_PLACEHOLDER_COLS",
    "ZERO_WIDTH_RE",
]
