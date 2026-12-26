"""Specification of a companion table for forms cleanup."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CompanionTableSpec:
    """Rule splitting selected columns into a companion TSV."""

    table_name: str
    column_suffix: str = ""
    columns: tuple[str, ...] = ()
    table_part: str = ""
    key_column: str = "record_row"
    context_columns: tuple[str, ...] = ()
    default_value: str = ""
    always_record: bool = False
    long_format_column: str = ""
