"""Functions of the ``lifted_tables`` stage."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.constants import SEPARATOR

if TYPE_CHECKING:
    from collections.abc import Collection


def part(name: str, key: str) -> str:
    """Return the name of the column of ``key`` of ``name``."""
    return f"{name}{SEPARATOR}{key}"


def is_present(name: str, original: Collection[str]) -> bool:
    """Return whether ``name`` starts from a column of ``original``."""
    return name.partition(SEPARATOR)[0] in original
