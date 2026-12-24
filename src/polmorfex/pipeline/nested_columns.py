"""Nested Arrow columns derived from the types of ``Entry`` fields."""

import json
from functools import cache
from types import UnionType
from typing import (
    TYPE_CHECKING,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

import pyarrow as pa

from polmorfex.pipeline.types import SCALARS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from typing import Protocol, TypeGuard

    class RecordType(Protocol):
        """A ``NamedTuple`` class that builds its values from fields."""

        _fields: tuple[str, ...]

        def __call__(self, **fields: object) -> object:
            """Build a record from its field values."""
            ...

    class RecordValue(Protocol):
        """A ``NamedTuple`` instance with named fields."""

        _fields: tuple[str, ...]

        def __iter__(self) -> Iterator[object]:
            """Iterate over the field values in order."""
            ...


def is_record(kind: object) -> TypeGuard[RecordType]:
    """Tell whether ``kind`` is a ``NamedTuple`` class."""
    return (
        isinstance(kind, type)
        and issubclass(kind, tuple)
        and hasattr(kind, "_fields")
    )


def unwrapped(kind: object) -> tuple[object, bool]:
    """Return ``kind`` without ``| None``, and whether it had it."""
    if get_origin(kind) in {UnionType, Union}:
        inner = [arg for arg in get_args(kind) if arg is not type(None)]
        return inner[0], True
    return kind, False


def arrow_type(kind: object) -> pa.DataType:
    """Return the Arrow type that stores values of ``kind``."""
    kind, _ = unwrapped(kind)
    if get_origin(kind) is tuple:
        return pa.list_(arrow_type(get_args(kind)[0]))
    if is_record(kind):
        hints = get_type_hints(kind)
        return pa.struct(
            [pa.field(name, arrow_type(hints[name])) for name in kind._fields]
        )
    # After the checks above, any remaining key is a plain type.
    return SCALARS[cast("type", kind)]


def to_arrow(value: object) -> object:
    """Turn a value into what ``pyarrow.array`` accepts."""
    if value is None or isinstance(value, str | int | bool):
        return value
    if hasattr(value, "_fields"):
        record = cast("RecordValue", value)
        return {
            name: to_arrow(item)
            for name, item in zip(record._fields, record, strict=True)
        }
    return [to_arrow(item) for item in cast("Iterable[object]", value)]


@cache
def decoder_for(kind: object) -> Callable[[object], object]:
    """Build a cached decoder that rebuilds values of ``kind``."""
    base, optional = unwrapped(kind)
    none_value: object = None if optional else ()
    if get_origin(base) is tuple:
        item_decoder = decoder_for(get_args(base)[0])

        def decode_tuple(value: object) -> object:
            """Rebuild a tuple value, decoding each of its elements."""
            if value is None:
                return none_value
            if not value:
                return ()
            return tuple(
                item_decoder(element)
                for element in cast("Iterable[object]", value)
            )

        return decode_tuple
    if is_record(base):
        hints = get_type_hints(base)
        record = base
        fields = tuple(
            (name, decoder_for(hints[name])) for name in record._fields
        )

        def decode_record(value: object) -> object:
            """Rebuild a record value, decoding each of its fields."""
            if value is None:
                return none_value
            data = cast("dict[str, object]", value)
            return record(
                **{
                    name: field_decoder(raw)
                    for name, field_decoder in fields
                    if (raw := data.get(name)) is not None
                }
            )

        return decode_record

    def decode_scalar(value: object) -> object:
        """Return the value, mapping ``None`` to its empty form."""
        return none_value if value is None else value

    return decode_scalar


def from_arrow(kind: object, value: object) -> object:
    """Rebuild a value of ``kind`` from what Arrow gives back."""
    return decoder_for(kind)(value)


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
