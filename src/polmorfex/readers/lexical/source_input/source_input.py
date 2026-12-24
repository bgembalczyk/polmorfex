"""The ``SourceInput`` class."""

import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING
from xml.etree.ElementTree import ParseError

from polmorfex.readers.base import (
    Parser,
    RichRecord,
    find_tab_data_offset,
    lines,
    plain_as_rich,
    split_byte_ranges,
)
from polmorfex.readers.lexical.constants import KORBA_MORPH_SUFFIX
from polmorfex.readers.lexical.parsers import (
    ARCHIVE_MEMBER_PARSERS,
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
    """One file, byte range, or zip member slice for a worker."""

    source: SourceFlag
    parser: Parser
    path: Path
    span: tuple[int, int] | None = None
    members: tuple[str, ...] | None = None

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

    @classmethod
    def from_zip_members(
        cls,
        source: SourceFlag,
        parser: Parser,
        archive_path: Path,
        chunks: int,
    ) -> list[SourceInput]:
        """Split KORBA XML members into round-robin chunks."""
        if not archive_path.is_file():
            msg = f"Archive {archive_path} does not exist"
            raise FileNotFoundError(msg)
        with zipfile.ZipFile(archive_path) as archive:
            members = sorted(
                name
                for name in archive.namelist()
                if name.endswith(KORBA_MORPH_SUFFIX)
            )
        if not members:
            msg = f"No {KORBA_MORPH_SUFFIX} files found in {archive_path}"
            raise ValueError(msg)
        bucket_count = max(1, min(chunks, len(members)))
        # Round-robin distributes large and small XML files evenly.
        buckets = [
            tuple(members[i::bucket_count]) for i in range(bucket_count)
        ]
        return [
            cls(source, parser, archive_path, members=bucket)
            for bucket in buckets
        ]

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
        if self.members is None:
            msg = "KORBA zip members are not set"
            raise RuntimeError(msg)
        with zipfile.ZipFile(self.path) as archive:
            for member in self.members:
                try:
                    yield from ARCHIVE_MEMBER_PARSERS[self.parser](
                        archive.read(member)
                    )
                except (ParseError, KeyError, ValueError) as exc:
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
