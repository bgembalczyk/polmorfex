"""The ``_QualifiedSplit`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.core.morphology import (
        Pair,
    )


@dataclass(slots=True)
class _QualifiedSplit:
    promoted: dict[Pair, int]
    remaining: dict[Pair, int]
    archaic: dict[Pair, int]
    dialect: dict[Pair, int]
    rare: dict[Pair, int]
