"""The ``SourceFile`` class."""

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources import download
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from polmorfex.sources.manifest_schema import FileSchema, StorageMode


@dataclass(frozen=True, slots=True)
class SourceFile:
    """Single file entry declared in a ``SOURCE.yaml`` manifest."""

    path: str
    sha256: str | None
    storage: StorageMode = "git"
    url: str | None = None
    expected_bytes: int | None = None
    expected_rows: int | None = None
    columns: tuple[str, ...] = ()
    sha1sums_url: str | None = None
    # The part of a dataset the file holds, e.g. ``train``.
    split: str = ""

    @classmethod
    def from_schema(cls, entry: FileSchema) -> SourceFile:
        """Build the runtime file entry from its validated schema."""
        return cls(
            path=entry.path,
            sha256=entry.sha256.lower() if entry.sha256 else None,
            storage=entry.storage,
            url=entry.url,
            expected_bytes=entry.expected_bytes,
            expected_rows=entry.stats.rows if entry.stats else None,
            columns=entry.columns,
            sha1sums_url=entry.sha1sums_url,
            split=entry.split,
        )

    def verify(self, file_path: Path, algorithm: str, digest: str) -> None:
        """Raise ``SourceError`` if ``file_path`` fails its checks."""
        if not file_path.is_file():
            msg = f"Missing source file: {file_path}"
            raise SourceError(msg)
        if self.expected_bytes is not None:
            actual_bytes = file_path.stat().st_size
            if actual_bytes != self.expected_bytes:
                msg = (
                    f"Size mismatch for {file_path}: "
                    f"expected {self.expected_bytes}, got {actual_bytes}"
                )
                raise SourceError(msg)
        actual = download.compute_digest(file_path, algorithm)
        if actual != digest:
            msg = (
                f"SHA-{algorithm[3:]} mismatch for {file_path}: "
                f"expected {digest}, got {actual}"
            )
            raise SourceError(msg)

    def is_valid(self, file_path: Path, algorithm: str, digest: str) -> bool:
        """Return True if ``file_path`` passes its checks."""
        try:
            self.verify(file_path, algorithm, digest)
        except SourceError:
            return False
        return True

    def fetch_verified(
        self, url: str, target: Path, algorithm: str, digest: str
    ) -> None:
        """Download ``url`` to ``target`` after the file checks."""
        # Attribute access keeps ``download_file`` patchable in
        # its module (tests patch it there).
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
            part_path = Path(temporary) / target.name
            download.download_file(url, part_path)
            self.verify(part_path, algorithm, digest)
            part_path.replace(target)
