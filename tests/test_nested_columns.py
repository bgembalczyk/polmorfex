"""Tests of the nested columns of the Stage 00c tables."""

from typing import TYPE_CHECKING

import pyarrow as pa

from polmorfex.pipeline.nested_columns import (
    arrow_type,
    from_arrow,
    render_json,
    to_arrow,
)
from polmorfex.pipeline.parsed_parquet import parquet_readers, write_parquet
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import (
    Analysis,
    Context,
    Feature,
    Morph,
    Part,
    Relation,
    Sense,
)

if TYPE_CHECKING:
    from pathlib import Path

ORIGIN = {"source_table": "records", "source_field": "form"}


def full_entry() -> Entry:
    """Return an entry with every kind of nested value."""
    analysis = Analysis(
        "kupić",
        pos="praet",
        tag="praet:sg:f:perf",
        features=(Feature("Case", "Nom"),),
    )
    return Entry(
        "kupiłam",
        "kupić",
        analyses=(analysis, Analysis("kupić", tag="x")),
        parts=(Part("kupiła", 0, 6, analyses=(analysis,)), Part("m", 6, 7)),
        context=Context(sentence=3, no_space_after=True),
        morphs=(Morph("kup", 0, 3, (0, 1, 2)), Morph("iła", 3, 6, (3, 4, 5))),
        senses=(Sense(id="1.1", glosses=("to buy",), form_of=("kupić",)),),
        relations=(Relation("a", "b", "synonym", sense="1.1"),),
        source_qualifiers="a,b|c",
    )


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
        assert from_arrow(hint, to_arrow(value)) == value


def test_nested_columns_round_trip_through_parquet(tmp_path: Path) -> None:
    """The table keeps nested columns and reads them back as entries."""
    path = tmp_path / "entries.parquet"
    written = write_parquet(
        path, "x", [(full_entry(), ORIGIN), (Entry("kot"), ORIGIN)]
    )
    assert {"analyses", "parts", "context", "morphs"} <= set(written.columns)
    assert "templates" not in written.columns
    readers = parquet_readers(path, 1, Entry._fields)
    entries = [entry for reader in readers for entry in reader()]
    assert entries[0] == full_entry()
    assert entries[1] == Entry("kot")


def test_json_of_a_nested_value_is_compact() -> None:
    """The sample shows a nested value as JSON, and nothing if empty."""
    assert render_json(()) == ""
    assert render_json(None) == ""
    assert render_json((Feature("Case", "Nom"),)) == (
        '[{"name":"Case","value":"Nom"}]'
    )
