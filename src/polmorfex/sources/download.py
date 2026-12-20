"""Downloading source files and verifying their digests."""

import hashlib
import re
import shutil
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources.constants import (
    ALLOWED_SCHEMES,
    CHUNK_SIZE,
    TIMEOUT_SECONDS,
    USER_AGENT,
)
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from polmorfex.sources.dataclasses import SourceFile


def compute_sha256(file_path: Path) -> str:
    """Compute the lowercase hex SHA-256 digest of ``file_path``."""
    return compute_digest(file_path, "sha256")


def compute_digest(file_path: Path, algorithm: str) -> str:
    """Return the hex digest of ``file_path``."""
    with file_path.open("rb") as handle:
        return hashlib.file_digest(handle, algorithm).hexdigest()


def source_request(url: str) -> urllib.request.Request:
    """Build a request for ``url``, allowing only known schemes."""
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        msg = f"Unsupported URL scheme '{scheme}' in '{url}'"
        raise SourceError(msg)
    return urllib.request.Request(  # noqa: S310
        url, headers={"User-Agent": USER_AGENT}
    )


def download_file(url: str, destination: Path) -> None:
    """Download ``url`` to ``destination``.

    Not atomic: callers pass a temporary path and rename it after
    verification.
    """
    request = source_request(url)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with (
            urllib.request.urlopen(  # noqa: S310
                request,
                timeout=TIMEOUT_SECONDS,
            ) as response,
            destination.open("wb") as output,
        ):
            shutil.copyfileobj(response, output, CHUNK_SIZE)
    except OSError as exc:
        msg = f"Download failed for '{url}': {exc}"
        raise SourceError(msg) from exc


def latest_sha1(checksum_url: str, file_url: str) -> str:
    """Fetch the SHA-1 of ``file_url`` from a checksum file."""
    request = source_request(checksum_url)
    try:
        with urllib.request.urlopen(  # noqa: S310
            request, timeout=TIMEOUT_SECONDS
        ) as response:
            data = response.read(CHUNK_SIZE + 1)
        if len(data) > CHUNK_SIZE:
            msg = f"Checksum list is too large: '{checksum_url}'"
            raise SourceError(msg)
        contents = data.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"Cannot read checksums from '{checksum_url}': {exc}"
        raise SourceError(msg) from exc

    filename = urllib.parse.urlsplit(file_url).path.rsplit("/", 1)[-1]
    # Wikimedia lists dated filenames even under /latest/.
    filename_pattern = re.escape(filename).replace(
        re.escape("-latest-"), r"-[0-9]{8}-"
    )
    matches: list[str] = re.findall(
        rf"^([0-9a-f]{{40}})[ \t]+\*?{filename_pattern}\r?$",
        contents,
        flags=re.MULTILINE,
    )
    if len(matches) != 1:
        msg = f"Expected one SHA-1 for '{filename}' in '{checksum_url}'"
        raise SourceError(msg)
    return matches[0]


def fetch_verified(
    url: str, target: Path, item: SourceFile, algorithm: str, digest: str
) -> None:
    """Download ``url`` to ``target`` after the file checks."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        part_path = Path(temporary) / target.name
        download_file(url, part_path)
        verify_file(part_path, item, algorithm, digest)
        part_path.replace(target)


def verify_file(
    file_path: Path, item: SourceFile, algorithm: str, digest: str
) -> None:
    """Raise ``SourceError`` if ``file_path`` fails its checks."""
    if not file_path.is_file():
        msg = f"Missing source file: {file_path}"
        raise SourceError(msg)
    if item.expected_bytes is not None:
        actual_bytes = file_path.stat().st_size
        if actual_bytes != item.expected_bytes:
            msg = (
                f"Size mismatch for {file_path}: "
                f"expected {item.expected_bytes}, got {actual_bytes}"
            )
            raise SourceError(msg)
    actual = compute_digest(file_path, algorithm)
    if actual != digest:
        msg = (
            f"SHA-{algorithm[3:]} mismatch for {file_path}: "
            f"expected {digest}, got {actual}"
        )
        raise SourceError(msg)


def is_valid(
    file_path: Path, item: SourceFile, algorithm: str, digest: str
) -> bool:
    """Return True if ``file_path`` passes its checks."""
    try:
        verify_file(file_path, item, algorithm, digest)
    except SourceError:
        return False
    return True
