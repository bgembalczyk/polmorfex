"""The ``SourceFile`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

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
