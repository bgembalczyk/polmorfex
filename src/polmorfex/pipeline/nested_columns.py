"""Nested Arrow columns derived from the types of ``Entry`` fields."""

import json
from functools import cache
from types import UnionType
from typing import (
    TYPE_CHECKING,
    Any,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)

import pyarrow as pa

if TYPE_CHECKING:
    from collections.abc import Callable

SCALARS: dict[type, pa.DataType] = {
    str: pa.string(),
    int: pa.int64(),
    bool: pa.bool_(),
}


def is_record(kind: object) -> bool:
    """Tell whether ``kind`` is a ``NamedTuple`` class."""
    return (
        isinstance(kind, type)
        and issubclass(kind, tuple)
        and hasattr(kind, "_fields")
    )


def unwrapped(kind: Any) -> tuple[Any, bool]:  # noqa: ANN401
    """Return ``kind`` without ``| None``, and whether it had it."""
    if get_origin(kind) in {UnionType, Union}:
        inner = [arg for arg in get_args(kind) if arg is not type(None)]
        return inner[0], True
    return kind, False


def arrow_type(kind: Any) -> pa.DataType:  # noqa: ANN401
    """Return the Arrow type that stores values of ``kind``."""
    kind, _ = unwrapped(kind)
    if get_origin(kind) is tuple:
        return pa.list_(arrow_type(get_args(kind)[0]))
    if is_record(kind):
        hints = get_type_hints(kind)
        return pa.struct(
            [pa.field(name, arrow_type(hints[name])) for name in kind._fields]
        )
    return SCALARS[kind]


def to_arrow(value: object) -> object:
    """Turn a value into what ``pyarrow.array`` accepts."""
    if value is None or isinstance(value, str | int | bool):
        return value
    if hasattr(value, "_fields"):
        return {
            name: to_arrow(item)
            for name, item in zip(
                value._fields,
                value,  # type: ignore[call-overload]
                strict=True,
            )
        }
    return [to_arrow(item) for item in value]  # type: ignore[attr-defined]


@cache
def decoder_for(kind: Any) -> Callable[[object], object]:  # noqa: ANN401
    """Build a cached decoder that rebuilds values of ``kind``."""
    base, optional = unwrapped(kind)
    none_value: object = None if optional else ()
    if get_origin(base) is tuple:
        item_decoder = decoder_for(get_args(base)[0])

        def decode_tuple(value: object) -> object:
            if value is None:
                return none_value
            if not value:
                return ()
            return tuple(item_decoder(element) for element in value)  # type: ignore[attr-defined]

        return decode_tuple
    if is_record(base):
        hints = get_type_hints(base)
        fields = tuple(
            (name, decoder_for(hints[name])) for name in base._fields
        )

        def decode_record(value: object) -> object:
            if value is None:
                return none_value
            data: dict[str, Any] = value  # type: ignore[assignment]
            return base(
                **{
                    name: field_decoder(raw)
                    for name, field_decoder in fields
                    if (raw := data.get(name)) is not None
                }
            )

        return decode_record

    def decode_scalar(value: object) -> object:
        return none_value if value is None else value

    return decode_scalar


def from_arrow(kind: Any, value: object) -> object:  # noqa: ANN401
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
