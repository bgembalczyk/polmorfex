"""Type aliases shared by the consumers of entries."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from polmorfex.readers.base.entry import Entry

type EntryReader = Callable[[], Iterator[Entry]]
