"""Registry of the Stage 00c word adapters."""

from typing import TYPE_CHECKING

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.types import Adapter, Normalized

ADAPTERS: SourceRegistry[Adapter] = SourceRegistry(
    "ADAPTERS",
    {},
)


def normalize_words(source: str, path: Path) -> Iterator[Normalized]:
    """Yield entries and their record provenance from Stage 00b."""
    if source not in ADAPTERS:
        msg = f"No Stage 00c adapter for {source}"
        raise ValueError(msg)
    with path.open(encoding="utf-8") as handle:
        header = split_tsv_line(next(handle))
        rows = (
            dict(zip(header, split_tsv_line(line), strict=True))
            for line in handle
        )
        yield from ADAPTERS[source](rows)
