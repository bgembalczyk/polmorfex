"""Rule dataclass for derived head templates."""

from dataclasses import dataclass

from polmorfex.pipeline.inflected_cleanup.constants import (
    DERIVED_HEAD_COLUMNS,
    HEAD_ARGS2_EXCEPTION_TABLE,
)


@dataclass(frozen=True, slots=True)
class DerivedHeadRule:
    """Rule omitting derivable ``head_templates.*`` on a split part."""

    table_part: str = "inflected_forms"
    exceptions_table: str = HEAD_ARGS2_EXCEPTION_TABLE
    key_column: str = "inflected_row"
    columns: tuple[str, ...] = DERIVED_HEAD_COLUMNS
