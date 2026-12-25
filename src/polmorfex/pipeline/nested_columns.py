"""Nested Arrow columns derived from the types of ``Entry`` fields."""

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
    from typing import Protocol, TypeGuard

    class RecordType(Protocol):
        """A ``NamedTuple`` class that builds its values from fields."""

        def __call__(self, **fields: object) -> object:
            """Build a record from its field values."""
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
            [pa.field(name, arrow_type(hint)) for name, hint in hints.items()]
        )
    # After the checks above, any remaining key is a plain type.
    return SCALARS[cast("type", kind)]
