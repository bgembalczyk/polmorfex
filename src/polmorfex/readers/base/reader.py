"""The abstract reader every imported source is read through."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, ClassVar, Self

from polmorfex.readers.base.files import declared_files
from polmorfex.sources import resolve_file_path

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.readers.base.entry import Entry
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
