"""The ``FilterRule`` dataclass and ``RemovedRule`` named tuple."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True, slots=True)
class FilterRule:
    """Named exclusion rule applied to collected stage items."""

    name: str
    description: str
    matches: Callable[[str], bool]
    # Word list only: keep a word a dictionary has, and keep the log of
    # removed words out of Git because it may hold personal data.
    spares_listed: bool = False
    local_only: bool = False

    def excludes(self, word: str, *, listed: bool = False) -> bool:
        """Return True when the rule drops ``word``.

        A ``spares_listed`` rule keeps a word a dictionary lists.
        """
        return not (listed and self.spares_listed) and self.matches(word)


class RemovedRule[K](NamedTuple):
    """Items removed by one rule."""

    name: str
    description: str
    matches: list[tuple[K, int]]
