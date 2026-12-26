"""Native column names of the ``word_extraction`` stage.

They serve the extractors that rename native columns before writing
their own table layout.
"""

from typing import TYPE_CHECKING

from polmorfex.pipeline.word_extraction.constants import BASE_COLUMNS

if TYPE_CHECKING:
    from collections.abc import Sequence


def native_names(columns: Sequence[str]) -> tuple[str, ...]:
    """Return the native column names, renaming those that clash."""
    return tuple(
        f"raw_{name}" if name in BASE_COLUMNS else name or "raw_unnamed_column"
        for name in columns
    )
