"""The ``FilterRule`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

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
