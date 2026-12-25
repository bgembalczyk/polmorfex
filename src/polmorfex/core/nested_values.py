"""Helpers to store and render nested values of ``Entry`` fields."""

import json
from typing import TYPE_CHECKING, cast, get_type_hints

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from typing import Protocol

    class RecordValue(Protocol):
        """A ``NamedTuple`` instance with named fields."""

        def __iter__(self) -> Iterator[object]:
            """Iterate over the field values in order."""
            ...


def to_arrow(value: object) -> object:
    """Turn a value into what ``pyarrow.array`` accepts."""
    if value is None or isinstance(value, str | int | bool):
        return value
    if hasattr(value, "_fields"):
        record = cast("RecordValue", value)
        return {
            name: to_arrow(item)
            for name, item in zip(
                get_type_hints(type(record)), record, strict=True
            )
        }
    return [to_arrow(item) for item in cast("Iterable[object]", value)]


def pruned(value: object) -> object:
    """Drop the empty keys of records, so a sample stays readable."""
    if isinstance(value, dict):
        kept = {key: pruned(item) for key, item in value.items()}
        return {
            key: item
            for key, item in kept.items()
            if item not in ("", None, [], {})
        }
    if isinstance(value, list):
        return [pruned(item) for item in value]
    return value


def render_json(value: object) -> str:
    """Render a nested value as compact JSON, or nothing if empty."""
    encoded = pruned(to_arrow(value))
    if encoded in (None, [], ()):
        return ""
    return json.dumps(encoded, ensure_ascii=False, separators=(",", ":"))


__all__ = ["RecordValue", "pruned", "render_json", "to_arrow"]
