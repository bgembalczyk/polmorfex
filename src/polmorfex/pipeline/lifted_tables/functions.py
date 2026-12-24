"""Functions of the ``lifted_tables`` stage."""

from typing import TYPE_CHECKING, NoReturn

from polmorfex.pipeline.lifted_tables.constants import SEPARATOR

if TYPE_CHECKING:
    from collections.abc import Collection

    from polmorfex.pipeline.types import Keys


def refuse(value: object) -> NoReturn:
    """Refuse a value that the columns would not keep."""
    msg = f"JSON value has content outside the columns: {value!r}"
    raise ValueError(msg)


def part(name: str, key: str) -> str:
    """Return the name of the column of ``key`` of ``name``."""
    return f"{name}{SEPARATOR}{key}"


def is_present(name: str, original: Collection[str]) -> bool:
    """Return whether ``name`` starts from a column of ``original``."""
    return name.partition(SEPARATOR)[0] in original


def kept_keys(lists: Keys, skip: Keys, drop: frozenset[str]) -> Keys:
    """Return the keys of ``lists`` that stay after skip and drop."""
    return {
        name: tuple(key for key in keys if key not in skip.get(name, ()))
        for name, keys in lists.items()
        if name not in drop
    }
