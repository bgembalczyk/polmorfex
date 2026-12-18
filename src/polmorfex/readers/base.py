"""Base class for per-source readers."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, ClassVar, Self, override

from polmorfex.core.readers import (
    Parser,
    SourceInput,
    declared_files,
    split_input,
    split_zip_members,
)
from polmorfex.core.word_readers import Entry, read_source
from polmorfex.sources import resolve_file_path

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.source_flags import SourceFlag
    from polmorfex.sources import SourceManifest


class Reader(ABC):
    """Base class for readers of every imported source."""

    source_id: ClassVar[str]
    files: ClassVar[tuple[str, ...]] = ()
    file_suffix: ClassVar[str] = ""

    def __init__(self, paths: tuple[Path, ...]) -> None:
        """Bind the resolved input file paths for this reader."""
        self.paths = paths

    @classmethod
    def from_manifest(
        cls,
        manifest: SourceManifest,
        downloads_dir: Path,
        workers: int = 1,
    ) -> list[Self]:
        """Build one or more reader slices from ``manifest``."""
        del workers
        if cls.file_suffix:
            paths = tuple(
                declared_files(manifest, downloads_dir, cls.file_suffix)
            )
        else:
            resolved = {
                item.path: resolve_file_path(manifest, item, downloads_dir)
                for item in manifest.files
            }
            paths = tuple(resolved[name] for name in cls.files)
        return [cls(paths)]

    @abstractmethod
    def read(self) -> Iterator[Entry]:
        """Yield ``Entry`` records parsed from this reader's input."""

    def __call__(self) -> Iterator[Entry]:
        """Allow using a reader instance as a zero-argument callable."""
        return self.read()


class SourceInputReader(Reader):
    """Reader backed by a ``SourceInput`` slice for parallel sources."""

    source_flag: ClassVar[SourceFlag]
    chunk_divisor: ClassVar[int] = 0

    def __init__(self, source_input: SourceInput) -> None:
        """Bind the ``SourceInput`` slice to read."""
        super().__init__((source_input.path,))
        self.source_input = source_input

    @classmethod
    @abstractmethod
    def input_parser(cls) -> Parser:
        """Return the ``core.readers.Parser`` used for this source."""

    @classmethod
    @override
    def from_manifest(
        cls,
        manifest: SourceManifest,
        downloads_dir: Path,
        workers: int = 1,
    ) -> list[Self]:
        """Split ``manifest`` inputs into ``SourceInput`` slices."""
        chunks = (
            max(1, workers // cls.chunk_divisor) if cls.chunk_divisor else 0
        )
        parser = cls.input_parser()
        slices: list[SourceInput] = []
        for path in declared_files(manifest, downloads_dir, cls.file_suffix):
            if cls.file_suffix == ".zip":
                slices += split_zip_members(
                    cls.source_flag, parser, path, chunks
                )
            elif chunks:
                slices += split_input(cls.source_flag, parser, path, chunks)
            else:
                slices.append(SourceInput(cls.source_flag, parser, path))
        return [cls(item) for item in slices]

    @override
    def read(self) -> Iterator[Entry]:
        """Yield ``Entry`` records from ``self.source_input``."""
        return read_source(self.source_input)
