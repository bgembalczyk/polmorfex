"""The ``SourceInput`` class."""

import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.readers.base import (
    Parser,
    RichRecord,
    lines,
    plain_as_rich,
)
from polmorfex.readers.lexical.parsers import (
    RICH_PARSERS,
    parse_korba_xml,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from polmorfex.core.source_flags import SourceFlag
    from polmorfex.readers.base import Record


@dataclass(frozen=True, slots=True)
class SourceInput:
    """One file, byte range, or zip member slice for a worker."""

    source: SourceFlag
    parser: Parser
    path: Path
    span: tuple[int, int] | None = None
    members: tuple[str, ...] | None = None

    def parse_with[T](
        self,
        parser: Callable[[Iterable[str]], Iterator[T]],
    ) -> Iterator[T]:
        """Read the input through ``parser``."""
        try:
            yield from parser(lines(self.path, self.span))
        except (IndexError, KeyError, ValueError) as exc:
            where = f"{self.path} (bytes {self.span})"
            msg = f"Malformed input in {where}: {exc!r}"
            raise ValueError(msg) from exc

    def _iter_korba_zip(self) -> Iterator[RichRecord]:
        assert self.members is not None  # noqa: S101
        with zipfile.ZipFile(self.path) as archive:
            for member in self.members:
                try:
                    yield from parse_korba_xml(archive.read(member))
                except (ET.ParseError, KeyError, ValueError) as exc:
                    where = f"{self.path}:{member}"
                    msg = f"Malformed input in {where}: {exc!r}"
                    raise ValueError(msg) from exc

    def records(self) -> Iterator[Record]:
        """Read and parse the input."""
        if self.members is not None:
            for form, lemmas, _, _ in self._iter_korba_zip():
                yield form, lemmas
            return
        yield from self.parse_with(self.parser)

    def rich_records(self) -> Iterator[RichRecord]:
        """Read and parse with ``InflectionMeta`` flags and raw tag."""
        if self.members is not None:
            return self._iter_korba_zip()
        parser = RICH_PARSERS.get(self.parser)
        if parser is not None:
            return self.parse_with(parser)
        return self.parse_with(plain_as_rich(self.parser))
