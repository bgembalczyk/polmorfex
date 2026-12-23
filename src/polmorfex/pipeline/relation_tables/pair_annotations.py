"""Per-pair annotations of the ``relation_tables`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL

if TYPE_CHECKING:
    from polmorfex.core.types import Pair


@dataclass(frozen=True, slots=True)
class PairAnnotations:
    """Per-pair NKJP1M token frequencies and grammatical tags."""

    nkjp_freq: dict[Pair, int]
    tags: dict[Pair, str]

    def cells_for(self, pair: Pair) -> tuple[str, str]:
        """Return the frequency and tag cells for ``pair``."""
        return (
            str(self.nkjp_freq.get(pair, 0)),
            self.tags.get(pair, EMPTY_CELL),
        )
