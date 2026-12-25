"""Tests of the nested columns of the Stage 00c tables."""

from typing import TYPE_CHECKING

import pyarrow as pa

from polmorfex.core.nested_values import (
    render_json,
    to_arrow,
)
from polmorfex.pipeline.nested_columns import (
    arrow_type,
)
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.parsed_parquet import (
    write_parquet,
)
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import (
    Context,
    Feature,
)
from tests.test_helpers import ORIGIN, decoded, full_entry, read_entries

if TYPE_CHECKING:
    from pathlib import Path


def test_types_follow_the_annotations() -> None:
    """A tuple is a list and a record is a struct."""
    assert str(arrow_type(tuple[str, ...])) == "list<item: string>"
    kind = arrow_type(Context | None)
    assert isinstance(kind, pa.StructType)
    assert [field.name for field in kind] == [
        "sentence",
        "position",
        "no_space_before",
        "no_space_after",
    ]


def test_values_survive_arrow_encoding() -> None:
    """Nested values come back equal, with defaults for missing keys."""
    entry = full_entry()
    for name in ("analyses", "parts", "context", "morphs", "senses"):
        value = getattr(entry, name)
        hint = Entry.__annotations__[name]
        assert decoded(hint, to_arrow(value)) == value


def test_nested_columns_round_trip_through_parquet(tmp_path: Path) -> None:
    """The table keeps nested columns and reads them back as entries."""
    path = tmp_path / "entries.parquet"
    written = write_parquet(
        path,
        "x",
        [Normalized(full_entry(), ORIGIN), Normalized(Entry("kot"), ORIGIN)],
    )
    assert {"analyses", "parts", "context", "morphs"} <= set(written.columns)
    assert "templates" not in written.columns
    entries = read_entries(path)
    assert entries[0] == full_entry()
    assert entries[1] == Entry("kot")


def test_json_of_a_nested_value_is_compact() -> None:
    """The sample shows a nested value as JSON, and nothing if empty."""
    assert render_json(()) == ""
    assert render_json(None) == ""
    assert render_json((Feature("Case", "Nom"),)) == (
        '[{"name":"Case","value":"Nom"}]'
    )
