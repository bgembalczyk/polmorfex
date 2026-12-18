"""The ``RemovedRule`` named tuple."""

from typing import NamedTuple


class RemovedRule[K](NamedTuple):
    """Items removed by one rule."""

    name: str
    description: str
    matches: list[tuple[K, int]]
