"""Helpers for building reader inputs from on-disk sources."""

from typing import TYPE_CHECKING

from polmorfex.readers.registry import READERS
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.readers.base import Reader


def reader_inputs(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
    source_ids: frozenset[str] | None = None,
) -> list[tuple[str, Reader]]:
    """Build ``(source_id, reader)`` pairs for all present manifests."""
    inputs: list[tuple[str, Reader]] = []
    for reader_cls in READERS:
        if source_ids is not None and reader_cls.source_id not in source_ids:
            continue
        if not any(sources_dir.glob(f"*/{reader_cls.source_id}/SOURCE.yaml")):
            continue
        manifest = find_manifest(sources_dir, reader_cls.source_id)
        inputs.extend(
            (reader_cls.source_id, reader)
            for reader in reader_cls.from_manifest(
                manifest, downloads_dir, workers
            )
        )
    return inputs
