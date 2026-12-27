"""Constants of the derived-rows package."""

from typing import Final

DERIVED_ROWS_KEY: Final = "derived_row_families"
EXCEPTIONS_TABLE: Final = "derived_rows_exceptions"
EXCEPTIONS_COLUMNS: Final[tuple[str, ...]] = ("record_row", "tag")
EXCEPTIONS_FILE_KEY: Final = "exceptions_file"

__all__ = [
    "DERIVED_ROWS_KEY",
    "EXCEPTIONS_COLUMNS",
    "EXCEPTIONS_FILE_KEY",
    "EXCEPTIONS_TABLE",
]
