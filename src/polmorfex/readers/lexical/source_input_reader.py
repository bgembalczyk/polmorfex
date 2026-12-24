"""Reader backed by a ``SourceInput`` slice for parallel sources."""

from abc import abstractmethod
from typing import TYPE_CHECKING, ClassVar, Self, override

from polmorfex.readers.base import Parser, Reader, declared_files
from polmorfex.readers.lexical.source_input import (
    SourceInput,
    split_input,
    split_zip_members,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.source_flags import SourceFlag
    from polmorfex.sources import SourceManifest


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
        """Return the ``Parser`` used for this source."""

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
