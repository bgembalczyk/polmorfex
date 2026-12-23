"""The ``SourceFile`` class."""

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from polmorfex.sources.types import StorageMode


def _parse_optional_metadata(
    entry: dict[object, object],
) -> tuple[int | None, tuple[str, ...]]:
    """Extract optional ``stats.rows`` and ``columns`` from an entry."""
    expected_rows: int | None = None
    raw_stats = entry.get("stats")
    if isinstance(raw_stats, dict):
        raw_rows = raw_stats.get("rows")
        if isinstance(raw_rows, int) and not isinstance(raw_rows, bool):
            expected_rows = raw_rows

    columns: tuple[str, ...] = ()
    raw_columns = entry.get("columns")
    if isinstance(raw_columns, list) and all(
        isinstance(col, str) for col in raw_columns
    ):
        columns = tuple(raw_columns)
    return expected_rows, columns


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
    def from_mapping(cls, raw: object, ctx: str) -> SourceFile:
        """Parse one file entry of a source manifest."""
        # Local import: manifest imports this module at module level.
        from polmorfex.sources.manifest import (  # noqa: PLC0415
            parse_checksums,
            require_str,
        )

        if not isinstance(raw, dict):
            msg = f"File entry in {ctx} must be a mapping"
            raise SourceError(msg)
        entry = cast("dict[object, object]", raw)
        path = require_str(entry, "path", ctx)
        raw_storage = entry.get("storage", "git")
        if raw_storage not in ("git", "external", "local"):
            msg = f"Unsupported storage '{raw_storage}' for '{path}' in {ctx}"
            raise SourceError(msg)
        storage: StorageMode = raw_storage

        sha256, sha1sums_url = parse_checksums(entry, path, storage, ctx)

        raw_url = entry.get("url")
        url: str | None = None
        if raw_url is not None:
            if not isinstance(raw_url, str) or not raw_url.strip():
                msg = f"Invalid 'url' for '{path}' in {ctx}"
                raise SourceError(msg)
            url = raw_url

        if storage == "external" and url is None:
            msg = f"External file '{path}' in {ctx} requires a 'url'"
            raise SourceError(msg)

        raw_bytes = entry.get("bytes")
        expected_bytes: int | None = None
        if raw_bytes is not None:
            if isinstance(raw_bytes, bool) or not isinstance(raw_bytes, int):
                msg = f"Invalid 'bytes' for '{path}' in {ctx}"
                raise SourceError(msg)
            expected_bytes = raw_bytes

        raw_split = entry.get("split", "")
        if not isinstance(raw_split, str):
            msg = f"Invalid 'split' for '{path}' in {ctx}"
            raise SourceError(msg)

        expected_rows, columns = _parse_optional_metadata(entry)

        return cls(
            path=path,
            sha256=sha256,
            storage=storage,
            url=url,
            expected_bytes=expected_bytes,
            expected_rows=expected_rows,
            columns=columns,
            sha1sums_url=sha1sums_url,
            split=raw_split,
        )

    def verify(self, file_path: Path, algorithm: str, digest: str) -> None:
        """Raise ``SourceError`` if ``file_path`` fails its checks."""
        # Local import: keeps download helpers out of import cycles.
        from polmorfex.sources.download import compute_digest  # noqa: PLC0415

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
        actual = compute_digest(file_path, algorithm)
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
        # Local import: tests patch ``download_file`` in its module.
        from polmorfex.sources.download import download_file  # noqa: PLC0415

        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
            part_path = Path(temporary) / target.name
            download_file(url, part_path)
            self.verify(part_path, algorithm, digest)
            part_path.replace(target)
