"""Type aliases shared by readers and their parsers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from polmorfex.readers.base.entry import Entry

type EntryReader = Callable[[], Iterator[Entry]]
type Record = tuple[str, list[str]]
type Parser = Callable[[Iterable[str]], Iterator[Record]]
type RichRecord = tuple[str, list[str], int, str]
type RichParser = Callable[[Iterable[str]], Iterator[RichRecord]]
