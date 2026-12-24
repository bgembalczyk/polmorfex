"""Reader of sources parsed into entries slice by slice."""

from abc import abstractmethod
from typing import TYPE_CHECKING, override

from polmorfex.readers.lexical.source_input_reader import SourceInputReader

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.readers.base import Entry


class ParsedEntriesReader(SourceInputReader):
    """Reader that turns each ``SourceInput`` slice into entries."""

    @staticmethod
    @abstractmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Turn the parsed rows of one slice into entries."""

    @override
    def read(self) -> Iterator[Entry]:
        """Yield entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)
