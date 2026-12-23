"""Reader for the BAN-PL Polish vulgarisms list."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base import Entry, Reader, text_lines

if TYPE_CHECKING:
    from collections.abc import Iterator


class BanPlVulgarismsReader(Reader):
    """Reader for the BAN-PL Polish vulgarisms list."""

    source_id = "ban_pl_vulgarisms"
    files: ClassVar[tuple[str, ...]] = ("polish_vulgarisms.txt",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield vulgar word forms."""
        for line in text_lines(self.paths[0]):
            yield Entry(line.strip(), qualifiers="wulg.")
