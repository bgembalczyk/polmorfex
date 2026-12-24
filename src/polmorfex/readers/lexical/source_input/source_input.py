"""The ``SourceInput`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.readers.base import (
    Parser,
    RichRecord,
    find_tab_data_offset,
    lines,
    plain_as_rich,
    split_byte_ranges,
)
from polmorfex.readers.lexical.parsers import (
    RICH_PARSERS,
    parse_tab,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from polmorfex.core.source_flags import SourceFlag
    from polmorfex.readers.base import Record


@dataclass(frozen=True, slots=True)
class SourceInput:
    """One file or byte range for a worker."""

    source: SourceFlag
    parser: Parser
    path: Path
    span: tuple[int, int] | None = None

    @classmethod
    def from_packed(
        cls,
        source: SourceFlag,
        parser: Parser,
        packed: Path,
        chunks: int,
    ) -> list[SourceInput]:
        """Prefer an unpacked copy, readable in byte ranges."""
        plain = packed.with_suffix("")
        if plain.is_file():
            start = find_tab_data_offset(plain) if parser is parse_tab else 0
            return [
                cls(source, parser, plain, span)
                for span in split_byte_ranges(plain, start, chunks)
            ]
        if packed.is_file():
            return [cls(source, parser, packed)]
        msg = f"Neither {plain} nor {packed} exists"
        raise FileNotFoundError(msg)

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

    def records(self) -> Iterator[Record]:
        """Read and parse the input."""
        yield from self.parse_with(self.parser)

    def rich_records(self) -> Iterator[RichRecord]:
        """Read and parse with ``InflectionMeta`` flags and raw tag."""
        parser = RICH_PARSERS.get(self.parser)
        if parser is not None:
            return self.parse_with(parser)
        return self.parse_with(plain_as_rich(self.parser))
