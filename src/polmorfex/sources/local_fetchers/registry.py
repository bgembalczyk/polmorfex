"""Registry of built-in local source fetchers."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.sources.local_fetchers.dataclasses import LocalFetcher

LOCAL_FETCHERS: SourceRegistry[dict[str, LocalFetcher]] = SourceRegistry(
    "LOCAL_FETCHERS",
    {},
)


def local_fetcher_for(source_id: str, item_path: str) -> LocalFetcher | None:
    """Return the built-in fetcher for ``(source_id, item_path)``."""
    return LOCAL_FETCHERS.get(source_id, {}).get(item_path)
