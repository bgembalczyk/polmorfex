"""Functions of the ``lifted_tables`` stage."""

import json
from typing import TYPE_CHECKING, NoReturn

from polmorfex.pipeline.lifted_tables.constants import SEPARATOR

if TYPE_CHECKING:
    from collections.abc import Collection

    from polmorfex.pipeline.types import Keys


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def refuse(value: object) -> NoReturn:
    """Refuse a value that the columns would not keep."""
    msg = f"JSON value has content outside the columns: {value}"
    raise ValueError(msg)


def escape(value: str) -> str:
    """Escape ``value`` for a tab-separated cell."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


def unescape(value: str) -> str:
    """Undo the escaping done by ``escape``."""
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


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
