"""Group-stream class of the Kaikki PL related cleanup package."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator


class GroupStream:
    """Hand out the groups of a sidecar table row by row."""

    def __init__(
        self, groups: Iterator[tuple[int, list[tuple[str, ...]]]]
    ) -> None:
        """Read the first group of ``groups``."""
        self._groups = groups
        self._head = next(groups, None)

    def take(self, row_num: int) -> list[tuple[str, ...]]:
        """Return the rows of 1-based ``row_num``."""
        if self._head is None or self._head[0] != row_num:
            return []
        items = self._head[1]
        self._head = next(self._groups, None)
        return items
