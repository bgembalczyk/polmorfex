"""Helpers for reading JSONL and TSV tables (REF-397)."""

from typing import TYPE_CHECKING, get_args, get_origin, get_type_hints

import pyarrow.parquet as pq

from polmorfex.pipeline.nested_columns import is_record, unwrapped
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from pathlib import Path

import json
from typing import TYPE_CHECKING, Any, cast


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read objects from a JSON Lines file."""
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


def decoded(kind: object, value: object) -> object:
    """Rebuild a value of ``kind`` from what Arrow gives back."""
    base, optional = unwrapped(kind)
    if value is None:
        return None if optional else ()
    if get_origin(base) is tuple:
        item = get_args(base)[0]
        return tuple(decoded(item, v) for v in cast("list[object]", value))
    if is_record(base):
        hints = get_type_hints(base)
        data = cast("dict[str, object]", value)
        return base(
            **{
                name: decoded(hint, data[name])
                for name, hint in hints.items()
                if data.get(name) is not None
            }
        )
    return value


def read_entries(path: Path) -> list[Entry]:
    """Return the entries of ``path``, absent columns as defaults."""
    entries = []
    for row in pq.read_table(path).to_pylist():
        # ``links`` is stored as a struct of names; ``inflection`` is a
        # struct whose names are the fields of ``Inflection``.
        if "links" in row:
            row["links"] = tuple(
                tuple(link.values()) for link in row["links"] or ()
            )
        entries.append(cast("Entry", decoded(Entry, row)))
    return entries
