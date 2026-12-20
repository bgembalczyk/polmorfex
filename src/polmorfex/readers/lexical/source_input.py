"""Splitting source files into per-worker input slices."""

import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import (
    Parser,
    RichRecord,
    declared_files,
    find_tab_data_offset,
    lines,
    plain_as_rich,
    split_byte_ranges,
)
from polmorfex.readers.lexical.constants import KORBA_MORPH_SUFFIX
from polmorfex.readers.lexical.parsers import (
    RICH_PARSERS,
    parse_korba,
    parse_korba_xml,
    parse_metamorphosis,
    parse_morphynet,
    parse_nkjp,
    parse_tab,
)
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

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


def split_input(
    source: SourceFlag,
    parser: Parser,
    packed: Path,
    chunks: int,
) -> list[SourceInput]:
    """Prefer an unpacked copy, which can be read in byte ranges."""
    plain = packed.with_suffix("")
    if plain.is_file():
        start = find_tab_data_offset(plain) if parser is parse_tab else 0
        return [
            SourceInput(source, parser, plain, span)
            for span in split_byte_ranges(plain, start, chunks)
        ]
    if packed.is_file():
        return [SourceInput(source, parser, packed)]
    msg = f"Neither {plain} nor {packed} exists"
    raise FileNotFoundError(msg)


def split_zip_members(
    source: SourceFlag,
    parser: Parser,
    archive_path: Path,
    chunks: int,
) -> list[SourceInput]:
    """Split KORBA morphosyntax XML members into round-robin chunks."""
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
    buckets = [tuple(members[i::bucket_count]) for i in range(bucket_count)]
    return [
        SourceInput(source, parser, archive_path, members=bucket)
        for bucket in buckets
    ]


def find_inputs(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
    sources: tuple[SourceFlag, ...],
) -> list[SourceInput]:
    """List the inputs of ``sources``, as named by their manifests."""
    plan: dict[SourceFlag, tuple[Parser, str, int]] = {
        SourceFlag.MORPHYNET: (parse_morphynet, ".tsv", 0),
        SourceFlag.UNISEGMENTS_METAMORPHOSIS: (
            parse_metamorphosis,
            ".useg",
            0,
        ),
        SourceFlag.SGJP: (parse_tab, ".tab.gz", max(1, workers // 2)),
        SourceFlag.POLIMORF: (parse_tab, ".tab.gz", max(1, workers // 2)),
        SourceFlag.NKJP1M: (parse_nkjp, ".jsonl.gz", max(1, workers // 4)),
        SourceFlag.KORBA: (parse_korba, ".zip", max(1, workers)),
    }
    inputs: list[SourceInput] = []
    for source in sources:
        parser, suffix, chunks = plan[source]
        manifest = find_manifest(sources_dir, source.source_id)
        for path in declared_files(manifest, downloads_dir, suffix):
            if suffix == ".zip":
                inputs += split_zip_members(source, parser, path, chunks)
            elif chunks:
                inputs += split_input(source, parser, path, chunks)
            else:
                inputs.append(SourceInput(source, parser, path))
    return inputs
