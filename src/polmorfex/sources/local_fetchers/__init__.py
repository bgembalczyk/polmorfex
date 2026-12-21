"""Built-in fetchers and extractors for ``storage: local`` sources."""

from polmorfex.sources.local_fetchers.dataclasses import LocalFetcher
from polmorfex.sources.local_fetchers.registry import (
    LOCAL_FETCHERS,
    local_fetcher_for,
)

__all__ = [
    "LOCAL_FETCHERS",
    "LocalFetcher",
    "local_fetcher_for",
]
