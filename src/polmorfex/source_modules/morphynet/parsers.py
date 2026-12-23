"""Line parsers of ``morphynet``."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.readers.base import Record


def parse_morphynet(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse derivations; both words of a row count as lemmas."""
    for line in lines_iter:
        parts = line.split("\t")
        yield "", [parts[0], parts[1]]
