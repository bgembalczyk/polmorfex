"""Descriptor for built-in local source fetchers."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest

    type LocalFetchFn = Callable[
        [SourceManifest, SourceFile, Path, Path], None
    ]


@dataclass(frozen=True, slots=True)
class LocalFetcher:
    """Recipe that builds or scrapes a ``storage: local`` file.

    When ``ratchet`` is True, the output comes from a live website and
    is verified with a non-shrinking row-count ratchet rather than an
    exact pre-recorded SHA-256 digest.
    """

    build: LocalFetchFn
    ratchet: bool = False
