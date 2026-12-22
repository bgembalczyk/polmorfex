"""The pinned 00c columns must stay in sync with the ``Entry`` model."""

from polmorfex.pipeline.parsed_parquet import ENTRY_COLUMNS, SCHEMA
from polmorfex.pipeline.parsed_sources import COLUMNS
from polmorfex.readers import Entry


def test_entry_columns_match_entry_fields() -> None:
    """A changed ``Entry`` must fail here, not reshape 00c."""
    assert Entry._fields == ENTRY_COLUMNS


def test_pinned_columns_drive_both_schemas() -> None:
    """Both 00c schemas begin with the pinned ``Entry`` columns."""
    count = len(ENTRY_COLUMNS)
    assert SCHEMA.names[:count] == list(ENTRY_COLUMNS)
    assert COLUMNS[:count] == ENTRY_COLUMNS
